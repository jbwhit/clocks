"""Tests for the gravitational time dilation forward model."""

import warnings

import numpy as np
import pytest

from clocks._support import density_support_mask
from clocks.physics import (
    WEAK_FIELD_LIMIT,
    PhysicsDomainError,
    _asinh_ratio,
    _density_potential_batch,
    _point_mass_potential_batch,
    clock_rates,
    clock_rates_batch,
    clock_rates_batch_multi,
    clock_rates_density_gaussian,
    clock_rates_density_gaussian_batch,
    compute_distances,
    gravitational_potential,
    time_dilation_factor,
)
from clocks.types import ClockArray, MassConfig


@pytest.mark.parametrize(
    "operation",
    [
        lambda: compute_distances(np.array([[0.0 + 1.0j]]), np.array([[1.0]])),
        lambda: compute_distances(
            np.array([[0.0]]), np.array([[1.0]]), track_offset=1.0 + 1.0j
        ),
        lambda: gravitational_potential(np.array([[1.0]]), np.array([0.01 + 1.0j])),
        lambda: time_dilation_factor(np.array([-0.01 + 1.0j])),
        lambda: clock_rates_batch(
            np.array([[1.0 + 1.0j]]),
            np.array([0.01]),
            ClockArray([[0.0]], track_offset=1.0),
        ),
        lambda: clock_rates_density_gaussian_batch(
            np.array([[0.0, 1.0, 0.01 + 1.0j]]),
            ClockArray([[0.0]], track_offset=1.0),
        ),
        lambda: clock_rates_density_gaussian_batch(
            np.array([[0.0, 1.0, 0.01]]),
            ClockArray([[0.0]], track_offset=1.0),
            integration_limit=10.0 + 1.0j,
        ),
    ],
)
def test_public_physics_inputs_reject_complex_values_without_warning(operation) -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(ValueError, match="real-valued"):
            operation()


class TestComputeDistances:
    def test_1d_single(self) -> None:
        clocks = np.array([[0.0], [3.0], [5.0]])
        masses = np.array([[1.0]])
        dist = compute_distances(clocks, masses)
        np.testing.assert_allclose(dist, [[1.0], [2.0], [4.0]])

    def test_2d(self) -> None:
        clocks = np.array([[0.0, 0.0], [3.0, 4.0]])
        masses = np.array([[0.0, 0.0]])
        dist = compute_distances(clocks, masses)
        np.testing.assert_allclose(dist, [[0.0], [5.0]])

    def test_track_offset(self) -> None:
        clocks = np.array([[0.0]])
        masses = np.array([[0.0]])
        dist = compute_distances(clocks, masses, track_offset=3.0)
        np.testing.assert_allclose(dist, [[3.0]])

    def test_multiple_masses(self) -> None:
        clocks = np.array([[0.0]])
        masses = np.array([[1.0], [4.0]])
        dist = compute_distances(clocks, masses)
        np.testing.assert_allclose(dist, [[1.0, 4.0]])

    def test_computed_distance_overflow_is_a_domain_error_without_warning(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="distance.*finite"):
                compute_distances(np.array([[1e308]]), np.array([[-1e308]]))

    def test_track_offset_overflow_is_a_domain_error_without_warning(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="distance.*finite"):
                compute_distances(np.array([[0.0]]), np.array([[0.0]]), 1e308)

    @pytest.mark.parametrize(
        ("clocks", "masses", "offset", "message"),
        [
            (np.array([0.0]), np.array([[1.0]]), 0.0, "clock_positions must be 2-D"),
            (
                np.array([[0.0]]),
                np.array([1.0]),
                0.0,
                "mass_positions must be 2-D",
            ),
            (
                np.array([[0.0]]),
                np.array([[1.0, 2.0]]),
                0.0,
                "spatial dimensions",
            ),
            (
                np.array([[np.nan]]),
                np.array([[1.0]]),
                0.0,
                "finite",
            ),
            (np.array([[0.0]]), np.array([[1.0]]), -1.0, "nonnegative"),
        ],
    )
    def test_rejects_malformed_inputs(
        self,
        clocks: np.ndarray,
        masses: np.ndarray,
        offset: float,
        message: str,
    ) -> None:
        with pytest.raises(ValueError, match=message):
            compute_distances(clocks, masses, offset)


class TestGravitationalPotential:
    def test_zero_mass(self) -> None:
        dist = np.array([[1.0, 2.0]])
        masses = np.array([0.0, 0.0])
        pot = gravitational_potential(dist, masses)
        np.testing.assert_allclose(pot, [0.0])

    def test_single_mass(self) -> None:
        dist = np.array([[2.0]])
        masses = np.array([0.04])
        pot = gravitational_potential(dist, masses)
        np.testing.assert_allclose(pot, [-0.02])

    def test_potential_is_negative(self) -> None:
        dist = np.array([[1.0], [2.0], [5.0]])
        masses = np.array([0.04])
        pot = gravitational_potential(dist, masses)
        assert np.all(pot < 0)

    def test_closer_is_deeper(self) -> None:
        dist = np.array([[1.0], [2.0], [5.0]])
        masses = np.array([0.04])
        pot = gravitational_potential(dist, masses)
        # More negative potential at closer distances
        assert pot[0] < pot[1] < pot[2]

    def test_zero_mass_at_zero_distance_contributes_exactly_zero(self) -> None:
        result = gravitational_potential(np.array([[0.0, 2.0]]), np.array([0.0, 0.04]))
        np.testing.assert_array_equal(result, np.array([-0.02]))

    def test_positive_mass_at_zero_distance_is_a_domain_error(self) -> None:
        with pytest.raises(PhysicsDomainError, match="zero distance"):
            gravitational_potential(np.array([[0.0]]), np.array([0.01]))

    def test_computed_potential_overflow_is_a_domain_error_without_warning(
        self,
    ) -> None:
        distance = np.nextafter(0.0, 1.0)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="potential.*finite"):
                gravitational_potential(np.array([[distance]]), np.array([1.0]))

    @pytest.mark.parametrize(
        ("distances", "masses", "message"),
        [
            (np.array([1.0]), np.array([0.01]), "distances must be 2-D"),
            (np.array([[1.0]]), np.array([[0.01]]), "masses must be 1-D"),
            (np.array([[1.0, 2.0]]), np.array([0.01]), "one column per mass"),
            (np.array([[np.inf]]), np.array([0.01]), "finite"),
            (np.array([[-1.0]]), np.array([0.01]), "nonnegative"),
            (np.array([[1.0]]), np.array([-0.01]), "nonnegative"),
        ],
    )
    def test_rejects_malformed_inputs(
        self, distances: np.ndarray, masses: np.ndarray, message: str
    ) -> None:
        with pytest.raises(ValueError, match=message):
            gravitational_potential(distances, masses)


class TestTimeDilation:
    def test_zero_potential(self) -> None:
        factor = time_dilation_factor(np.array([0.0, 0.0]))
        np.testing.assert_allclose(factor, [1.0, 1.0])

    def test_negative_potential_slows_clocks(self) -> None:
        factor = time_dilation_factor(np.array([-0.01]))
        assert 0.0 < factor[0] < 1.0

    def test_monotonic(self) -> None:
        pot = np.array([0.0, -0.01, -0.02, -0.03])
        factor = time_dilation_factor(pot)
        # Less negative potential → faster clock
        assert np.all(np.diff(factor) < 0)

    def test_accepts_validity_boundary_without_clamping(self) -> None:
        assert WEAK_FIELD_LIMIT == 0.1
        result = time_dilation_factor(np.array([-0.05, 0.0]))
        np.testing.assert_array_equal(result, np.sqrt(np.array([0.9, 1.0])))

    @pytest.mark.parametrize("potential", [-0.0500001, 0.001, np.nan, -np.inf])
    def test_rejects_outside_model_domain(self, potential: float) -> None:
        with pytest.raises(PhysicsDomainError):
            time_dilation_factor(np.array([potential]))

    def test_extreme_finite_potential_rejects_without_overflow_warning(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="weak-field"):
                time_dilation_factor(np.array([-1e308]))

    def test_requires_exact_nonempty_vector(self) -> None:
        with pytest.raises(ValueError, match="potential must be 1-D"):
            time_dilation_factor(np.array([[-0.01]]))
        with pytest.raises(ValueError, match="nonempty"):
            time_dilation_factor(np.array([]))


class TestClockRates:
    def test_zero_mass_gives_rate_one(self) -> None:
        mc = MassConfig(
            positions=np.array([[0.0]]),
            masses=np.array([0.0]),
        )
        ca = ClockArray(positions=np.array([[-5.0], [0.0], [5.0]]))
        rates = clock_rates(mc, ca)
        np.testing.assert_allclose(rates, [1.0, 1.0, 1.0])

    def test_symmetry(self) -> None:
        """Clocks equidistant from mass should have equal rates."""
        mc = MassConfig(
            positions=np.array([[0.0]]),
            masses=np.array([0.04]),
        )
        ca = ClockArray(
            positions=np.array([[-3.0], [3.0]]),
            track_offset=1.0,
        )
        rates = clock_rates(mc, ca)
        np.testing.assert_allclose(rates[0], rates[1])

    def test_closer_clock_is_slower(self) -> None:
        mc = MassConfig(
            positions=np.array([[0.0]]),
            masses=np.array([0.04]),
        )
        ca = ClockArray(
            positions=np.array([[1.0], [5.0]]),
            track_offset=1.0,
        )
        rates = clock_rates(mc, ca)
        assert rates[0] < rates[1]

    def test_dimension_agnostic_2d(self) -> None:
        mc = MassConfig(
            positions=np.array([[0.0, 0.0]]),
            masses=np.array([0.03]),
        )
        ca = ClockArray(positions=np.array([[3.0, 4.0], [-3.0, -4.0]]))
        rates = clock_rates(mc, ca)
        assert rates.shape == (2,)
        np.testing.assert_allclose(rates[0], rates[1])

    def test_dimension_agnostic_3d(self) -> None:
        mc = MassConfig(
            positions=np.array([[0.0, 0.0, 0.0]]),
            masses=np.array([0.02]),
        )
        ca = ClockArray(positions=np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]))
        rates = clock_rates(mc, ca)
        np.testing.assert_allclose(rates[0], rates[1])

    def test_rejects_mismatched_spatial_dimensions(self) -> None:
        mass = MassConfig(np.array([[0.0, 1.0]]), np.array([0.01]))
        clocks = ClockArray(np.array([[0.0]]), track_offset=1.0)
        with pytest.raises(ValueError, match="spatial dimensions"):
            clock_rates(mass, clocks)

    def test_rejects_singular_and_outside_weak_field_states(self) -> None:
        clocks = ClockArray(np.array([[0.0]]))
        with pytest.raises(PhysicsDomainError, match="zero distance"):
            clock_rates(MassConfig([[0.0]], [0.01]), clocks)

        offset_clocks = ClockArray(np.array([[0.0]]), track_offset=1.0)
        with pytest.raises(PhysicsDomainError, match="weak-field"):
            clock_rates(MassConfig([[0.0]], [0.051]), offset_clocks)

    def test_computed_overflow_is_a_domain_error_without_warning(self) -> None:
        mass = MassConfig(np.array([[1e308]]), np.array([0.01]))
        clocks = ClockArray(np.array([[-1e308]]))
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="distance.*finite"):
                clock_rates(mass, clocks)


class TestClockRatesBatch:
    def test_matches_scalar_1d(self) -> None:
        """Batch should match calling clock_rates per particle."""
        ca = ClockArray(
            positions=np.array([[-5.0], [0.0], [5.0]]),
            track_offset=1.0,
        )
        mass_positions = np.array([[1.0], [3.0], [-2.0]])
        masses = np.array([0.02, 0.03, 0.01])

        batch_result = clock_rates_batch(mass_positions, masses, ca)
        assert batch_result.shape == (3, 3)

        for i in range(3):
            mc = MassConfig(
                positions=mass_positions[i : i + 1], masses=masses[i : i + 1]
            )
            scalar_result = clock_rates(mc, ca)
            np.testing.assert_allclose(batch_result[i], scalar_result)

    def test_matches_scalar_2d(self) -> None:
        ca = ClockArray(
            positions=np.array([[0.0, 0.0], [3.0, 4.0], [-2.0, 1.0]]),
            track_offset=2.0,
        )
        mass_positions = np.array([[1.0, -1.0], [2.0, 3.0]])
        masses = np.array([0.02, 0.03])

        batch_result = clock_rates_batch(mass_positions, masses, ca)
        assert batch_result.shape == (2, 3)

        for i in range(2):
            mc = MassConfig(
                positions=mass_positions[i : i + 1], masses=masses[i : i + 1]
            )
            scalar_result = clock_rates(mc, ca)
            np.testing.assert_allclose(batch_result[i], scalar_result)

    def test_shape(self) -> None:
        ca = ClockArray(positions=np.array([[-5.0], [0.0], [5.0]]))
        mass_positions = np.array([[1.0], [2.0], [3.0], [4.0]])
        masses = np.array([0.01, 0.02, 0.03, 0.04])
        result = clock_rates_batch(mass_positions, masses, ca)
        assert result.shape == (4, 3)

    @pytest.mark.parametrize(
        ("positions", "masses", "message"),
        [
            (np.array([1.0]), np.array([0.01]), "mass_positions must be 2-D"),
            (np.array([[1.0]]), np.array([[0.01]]), "masses must be 1-D"),
            (np.array([[1.0], [2.0]]), np.array([0.01]), "same number"),
            (np.array([[1.0, 2.0]]), np.array([0.01]), "spatial dimensions"),
            (np.array([[np.nan]]), np.array([0.01]), "finite"),
            (np.array([[1.0]]), np.array([-0.01]), "nonnegative"),
        ],
    )
    def test_rejects_malformed_inputs(
        self, positions: np.ndarray, masses: np.ndarray, message: str
    ) -> None:
        clocks = ClockArray(np.array([[0.0]]), track_offset=1.0)
        with pytest.raises(ValueError, match=message):
            clock_rates_batch(positions, masses, clocks)

    def test_rejects_any_invalid_candidate(self) -> None:
        clocks = ClockArray(np.array([[0.0]]), track_offset=1.0)
        with pytest.raises(PhysicsDomainError, match="weak-field"):
            clock_rates_batch(np.array([[2.0], [0.0]]), np.array([0.01, 0.051]), clocks)

    def test_computed_distance_overflow_is_a_domain_error_without_warning(self) -> None:
        clocks = ClockArray(np.array([[-1e308]]), track_offset=0.0)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="point-mass state"):
                clock_rates_batch(np.array([[1e308]]), np.array([0.01]), clocks)

    def test_candidate_overflow_is_invalid_without_warning(self) -> None:
        clocks = ClockArray(np.array([[-1e308]]), track_offset=0.0)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            potential, valid = _point_mass_potential_batch(
                np.array([[[1e308]]]), np.array([[0.01]]), clocks
            )

        assert not valid[0]
        assert not np.all(np.isfinite(potential[0]))

    def test_extreme_finite_potential_is_invalid_without_warning(self) -> None:
        clocks = ClockArray(np.array([[0.0]]), track_offset=0.0)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            potential, valid = _point_mass_potential_batch(
                np.array([[[1.0]]]), np.array([[1e308]]), clocks
            )

        np.testing.assert_array_equal(potential, np.array([[-1e308]]))
        assert not valid[0]

    def test_public_batch_extreme_potential_rejects_without_warning(self) -> None:
        clocks = ClockArray(np.array([[0.0]]), track_offset=0.0)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="weak-field"):
                clock_rates_batch(np.array([[1.0]]), np.array([1e308]), clocks)


class TestClockRatesBatchMulti:
    def test_matches_scalar_1d_k2(self) -> None:
        """Batch multi should match calling clock_rates per particle for K=2 in 1D."""
        ca = ClockArray(
            positions=np.array([[-5.0], [0.0], [5.0]]),
            track_offset=1.0,
        )
        # 3 particles, each with 2 masses in 1D
        mass_positions = np.array(
            [
                [[1.0], [3.0]],
                [[-2.0], [4.0]],
                [[0.0], [-1.0]],
            ]
        )
        masses = np.array(
            [
                [0.02, 0.01],
                [0.03, 0.01],
                [0.01, 0.02],
            ]
        )

        batch_result = clock_rates_batch_multi(mass_positions, masses, ca)
        assert batch_result.shape == (3, 3)

        for i in range(3):
            mc = MassConfig(positions=mass_positions[i], masses=masses[i])
            scalar_result = clock_rates(mc, ca)
            np.testing.assert_allclose(batch_result[i], scalar_result)

    def test_matches_scalar_2d_k2(self) -> None:
        """Batch multi should match scalar for K=2 in 2D."""
        ca = ClockArray(
            positions=np.array([[0.0, 0.0], [3.0, 4.0], [-2.0, 1.0]]),
            track_offset=2.0,
        )
        mass_positions = np.array(
            [
                [[1.0, -1.0], [2.0, 3.0]],
                [[-1.0, 2.0], [0.5, -0.5]],
            ]
        )
        masses = np.array(
            [
                [0.02, 0.03],
                [0.01, 0.03],
            ]
        )

        batch_result = clock_rates_batch_multi(mass_positions, masses, ca)
        assert batch_result.shape == (2, 3)

        for i in range(2):
            mc = MassConfig(positions=mass_positions[i], masses=masses[i])
            scalar_result = clock_rates(mc, ca)
            np.testing.assert_allclose(batch_result[i], scalar_result)

    def test_k1_matches_single_mass_batch(self) -> None:
        """K=1 multi-mass batch should match the single-mass batch function."""
        ca = ClockArray(
            positions=np.array([[-5.0], [0.0], [5.0]]),
            track_offset=1.0,
        )
        mass_positions_single = np.array([[1.0], [3.0], [-2.0]])
        masses_single = np.array([0.02, 0.03, 0.01])

        # Single-mass batch
        result_single = clock_rates_batch(mass_positions_single, masses_single, ca)

        # Multi-mass batch with K=1
        mass_positions_multi = mass_positions_single[:, np.newaxis, :]  # (3, 1, 1)
        masses_multi = masses_single[:, np.newaxis]  # (3, 1)
        result_multi = clock_rates_batch_multi(mass_positions_multi, masses_multi, ca)

        np.testing.assert_allclose(result_multi, result_single)

    def test_shape(self) -> None:
        ca = ClockArray(positions=np.array([[-5.0], [0.0], [5.0]]))
        mass_positions = np.array(
            [
                [[1.0], [2.0]],
                [[3.0], [4.0]],
                [[-1.0], [-2.0]],
                [[0.0], [1.0]],
            ]
        )
        masses = np.array(
            [
                [0.01, 0.01],
                [0.01, 0.02],
                [0.02, 0.01],
                [0.0, 0.02],
            ]
        )
        result = clock_rates_batch_multi(mass_positions, masses, ca)
        assert result.shape == (4, 3)

    @pytest.mark.parametrize(
        ("positions", "masses", "message"),
        [
            (np.ones((2, 1)), np.ones((2, 1)), "mass_positions must be 3-D"),
            (np.ones((2, 1, 1)), np.ones(2), "masses must be 2-D"),
            (np.ones((2, 2, 1)), np.ones((2, 1)), "matching"),
            (np.ones((2, 1, 2)), np.ones((2, 1)), "spatial dimensions"),
            (np.array([[[np.nan]]]), np.array([[0.01]]), "finite"),
            (np.ones((1, 1, 1)), np.array([[-0.01]]), "nonnegative"),
        ],
    )
    def test_rejects_malformed_inputs(
        self, positions: np.ndarray, masses: np.ndarray, message: str
    ) -> None:
        clocks = ClockArray(np.array([[0.0]]), track_offset=1.0)
        with pytest.raises(ValueError, match=message):
            clock_rates_batch_multi(positions, masses, clocks)

    def test_private_candidate_evaluation_marks_invalid_without_warning(self) -> None:
        clocks = ClockArray(np.array([[0.0]]))
        positions = np.array([[[0.0]], [[1.0]], [[np.nan]]])
        masses = np.array([[0.01], [0.06], [0.01]])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            potential, valid = _point_mass_potential_batch(positions, masses, clocks)
        assert potential.shape == (3, 1)
        np.testing.assert_array_equal(valid, [False, False, False])


class TestGaussianDensity:
    def _make_clock_array(self) -> ClockArray:
        return ClockArray(
            positions=np.array([[-6.0], [-3.0], [0.0], [3.0], [6.0]]),
            track_offset=1.0,
        )

    def test_zero_amplitude_gives_rate_one(self) -> None:
        """Zero amplitude (no mass) should give rate 1.0 everywhere."""
        ca = self._make_clock_array()
        params = np.array([0.0, 1.0, 0.0])
        rates = clock_rates_density_gaussian(params, ca)
        np.testing.assert_allclose(rates, 1.0, atol=1e-10)

    def test_density_rates_below_one(self) -> None:
        """Nonzero mass density should produce rates below 1."""
        ca = self._make_clock_array()
        params = np.array([0.0, 2.0, 0.01])
        rates = clock_rates_density_gaussian(params, ca)
        assert np.all(rates < 1.0)

    def test_density_closer_clock_slower(self) -> None:
        """Clock nearer to the density center should tick slower."""
        ca = ClockArray(
            positions=np.array([[0.0], [5.0]]),
            track_offset=1.0,
        )
        params = np.array([0.0, 2.0, 0.01])
        rates = clock_rates_density_gaussian(params, ca)
        assert rates[0] < rates[1]

    def test_density_symmetry(self) -> None:
        """Equidistant clocks should have equal rates."""
        ca = ClockArray(
            positions=np.array([[-3.0], [3.0]]),
            track_offset=1.0,
        )
        params = np.array([0.0, 2.0, 0.01])
        rates = clock_rates_density_gaussian(params, ca)
        np.testing.assert_allclose(rates[0], rates[1], atol=1e-10)

    def test_narrow_density_approximates_point_mass(self) -> None:
        """Very narrow Gaussian should approximate a point mass."""
        ca = ClockArray(
            positions=np.array([[-5.0], [0.0], [5.0]]),
            track_offset=1.0,
        )
        # Narrow Gaussian: sigma=0.01, total mass ≈ A * sigma * sqrt(2*pi)
        sigma = 0.01
        total_mass = 0.02
        amplitude = total_mass / (sigma * np.sqrt(2 * np.pi))
        params = np.array([2.0, sigma, amplitude])

        density_rates = clock_rates_density_gaussian(params, ca)

        # Compare with point mass of same total mass at same location
        mc = MassConfig(positions=np.array([[2.0]]), masses=np.array([total_mass]))
        point_rates = clock_rates(mc, ca)

        np.testing.assert_allclose(density_rates, point_rates, atol=1e-6)

    def test_density_batch_matches_scalar(self) -> None:
        """Batch version should match scalar within numerical tolerance."""
        ca = self._make_clock_array()
        params_batch = np.array(
            [
                [0.0, 2.0, 0.01],
                [1.5, 1.0, 0.02],
                [-2.0, 3.0, 0.005],
            ]
        )

        batch_result = clock_rates_density_gaussian_batch(params_batch, ca)

        for i in range(len(params_batch)):
            scalar_result = clock_rates_density_gaussian(params_batch[i], ca)
            np.testing.assert_allclose(
                batch_result[i],
                scalar_result,
                atol=1e-4,
                err_msg=f"Mismatch for particle {i}",
            )

    @pytest.mark.parametrize("track_offset", [1.0, 0.5, 0.1, 0.05, 0.02, 0.01, 0.005])
    def test_density_batch_matches_scalar_across_offset_ratios(
        self, track_offset: float
    ) -> None:
        """Batch quadrature must resolve the kernel for any track_offset/sigma.

        The kernel ``1 / sqrt((x - c)^2 + h^2)`` has width ``h = track_offset``.
        A fixed grid over +/-10 sigma steps over that peak once
        ``track_offset / sigma`` falls below roughly 0.1, so the assertion is on
        the relative error of the *delay* ``1 - rate``, which is the physically
        meaningful quantity; the rates themselves all sit near 1.
        """
        ca = ClockArray(positions=np.array([[0.0]]), track_offset=track_offset)
        params = np.array([0.0, 1.0, 0.001])

        batch_rate = clock_rates_density_gaussian_batch(params[np.newaxis], ca)[0, 0]
        scalar_rate = clock_rates_density_gaussian(params, ca)[0]

        scalar_delay = 1.0 - scalar_rate
        assert scalar_delay > 0.0
        # 1e-5, not the 1e-6 an earlier revision met. That revision reached 1e-7
        # in exactly this geometry -- a clock on the profile centre with a sharp
        # kernel, which the sinh substitution is built for -- and was 321 times
        # the reference magnitude at track_offset 1e-8, 14% out with a far
        # clock, and 0.57% out at 1e15 coordinates. This one is within 1e-5
        # everywhere instead of 1e-7 here and unbounded elsewhere. For scale,
        # `main` misses this case by 29%.
        relative_delay_error = abs(batch_rate - scalar_rate) / scalar_delay
        assert relative_delay_error < 1e-5, (
            f"track_offset={track_offset}: batch delay differs from adaptive "
            f"scalar quadrature by {relative_delay_error:.3%}"
        )

    def test_density_batch_rejects_candidate_outside_weak_field(self) -> None:
        """A state the scalar model rejects must not survive the batch path.

        With ``track_offset=0.01`` the fixed grid underestimates ``|Phi|`` enough
        to accept a candidate that genuinely violates ``|2 Phi| <= 0.1``, and the
        support mask shares the same routine, so both must reject it.
        """
        ca = ClockArray(positions=np.array([[0.0]]), track_offset=0.01)
        params = np.array([0.0, 1.0, 0.005])

        with pytest.raises(PhysicsDomainError, match="weak-field"):
            clock_rates_density_gaussian(params, ca)
        with pytest.raises(PhysicsDomainError, match="weak-field"):
            clock_rates_density_gaussian_batch(params[np.newaxis], ca)

        mask = density_support_mask(
            params[np.newaxis],
            clock_array=ca,
            mu_range=(-8.0, 8.0),
            sigma_range=(0.1, 5.0),
            amplitude_range=(0.001, 0.03),
        )
        assert not bool(mask[0])

    def test_density_batch_matches_scalar_at_shipped_offset(self) -> None:
        """The shipped demo geometry must not move when quadrature changes.

        Sweeps in-support draws from the demo's own prior ranges at
        ``track_offset=1.0`` and pins batch/scalar agreement far below the
        demo's ``NOISE_STD = 0.005``.
        """
        ca = self._make_clock_array()
        rng = np.random.default_rng(20240514)
        draws = np.column_stack(
            (
                rng.uniform(-8.0, 8.0, 400),
                rng.uniform(0.1, 5.0, 400),
                rng.uniform(0.001, 0.030, 400),
            )
        )
        supported = draws[
            density_support_mask(
                draws,
                clock_array=ca,
                mu_range=(-8.0, 8.0),
                sigma_range=(0.1, 5.0),
                amplitude_range=(0.001, 0.030),
            )
        ]
        assert len(supported) > 50

        batch_rates = clock_rates_density_gaussian_batch(supported, ca)
        scalar_rates = np.array(
            [clock_rates_density_gaussian(params, ca) for params in supported]
        )

        max_difference = float(np.max(np.abs(batch_rates - scalar_rates)))
        assert max_difference < 1e-6, (
            f"shipped configuration moved by {max_difference:.3e}, which is not "
            "negligible against NOISE_STD=0.005"
        )

    def test_density_batch_rejects_far_clock_with_tiny_offset(self) -> None:
        """A clock many sigma from the profile must not lose the profile.

        An earlier ``sinh`` substitution concentrated its grid at the clock, so
        with the clock 9.25 sigma away and a tiny track_offset it starved the
        profile and understated ``|Phi|`` by about 14%, wrongly accepting this
        state. Here the true ``|2 Phi|`` is about 0.1042, so both paths must
        reject it.
        """
        ca = ClockArray(positions=np.array([[9.25]]), track_offset=1e-12)
        params = np.array([0.0, 1.0, 0.19])

        with pytest.raises(PhysicsDomainError, match="weak-field"):
            clock_rates_density_gaussian(params, ca)
        with pytest.raises(PhysicsDomainError, match="weak-field"):
            clock_rates_density_gaussian_batch(params[np.newaxis], ca)

        mask = density_support_mask(
            params[np.newaxis],
            clock_array=ca,
            mu_range=(-10.0, 10.0),
            sigma_range=(0.1, 5.0),
            amplitude_range=(0.001, 0.5),
        )
        assert not bool(mask[0])

    def test_density_batch_keeps_resolution_at_large_coordinates(self) -> None:
        """Absolute coordinates must not quantise the profile.

        Reconstructing ``x = c + h * sinh(u)`` and only then subtracting ``mu``
        rounds the profile onto the float spacing at ``mu`` -- 0.125 near 1e15 --
        which understated ``|Phi|`` enough to accept this state. The true
        ``|2 Phi|`` is about 0.1004, so it must be rejected.
        """
        centre = 1e15
        ca = ClockArray(positions=np.array([[centre + 8.0]]), track_offset=1e-4)
        params = np.array([centre, 1.0, 0.1575])

        with pytest.raises(PhysicsDomainError, match="weak-field"):
            clock_rates_density_gaussian_batch(params[np.newaxis], ca)

    @pytest.mark.parametrize("n_quad", [17, 200])
    def test_density_batch_rejects_truncated_profile_outside_weak_field(
        self, n_quad: int
    ) -> None:
        """A profile truncated at two sigma is integrated accurately and rejected.

        With ``integration_limit=2.0``, the Gaussian is still alive at both
        endpoints. ``n_quad=17`` is the smallest quadrature count that passes
        the resolution gate for ``limit=2.0``; both it and the default
        ``n_quad=200`` must certify the truncated potential (independent
        80-digit Decimal 48-point composite Gauss-Legendre in
        ``u = arcsinh(x / h)`` over ``[-arcsinh(2), arcsinh(2)]`` split at
        ``u = 0`` and ``arcsinh(±1)``: ``-0.05107138039125608``, 10 vs 20
        uniform panels per subinterval agree to ``1.4e-79``) and reject the
        state on weak-field grounds rather than failing the resolution gate.
        """
        ca = ClockArray(positions=np.array([[0.0]]), track_offset=1.0)
        params = np.array([[0.0, 1.0, 0.0264]])

        potential, converged = _density_potential_batch(params, ca, 2.0, n_quad)
        assert bool(converged[0, 0])
        assert potential[0, 0] == pytest.approx(-0.05107138039125608, rel=1e-6)
        assert abs(2.0 * potential[0, 0]) > WEAK_FIELD_LIMIT

        with pytest.raises(PhysicsDomainError, match="weak-field"):
            clock_rates_density_gaussian_batch(
                params, ca, integration_limit=2.0, n_quad=n_quad
            )

    def test_density_batch_survives_extreme_amplitude(self) -> None:
        """Batch quadrature must not carry the amplitude into the ordinate sum.

        Summing ordinates pre-multiplied by a ``1e308`` amplitude overflows to
        ``-inf`` before the interval width is applied. Factoring the amplitude
        out of the integral keeps the result finite and accurate.
        """
        ca = ClockArray(positions=np.array([[10.0]]), track_offset=0.5)
        params = np.array([[0.0, 1.0, 1e308]])

        with warnings.catch_warnings():
            warnings.simplefilter("error")
            potential, converged = _density_potential_batch(params, ca, 10.0, 200)

        assert converged.all()
        assert np.isfinite(potential).all()
        np.testing.assert_allclose(potential[0, 0], -2.529157059929335e307, rtol=1e-12)

    @pytest.mark.parametrize(
        ("params", "clock_position", "track_offset", "expected"),
        [
            # Bounds so narrow that both endpoints minus the clock round to the
            # same float: a sinh-substituted grid collapsed to zero width.
            ((0.0, 1e-18, 3e16), 1.0, 1.0, -0.0531736155271655),
            # Amplitude large enough to overflow a summation that carries it.
            ((0.0, 1e-310, 1e308), 0.0, 10.0, -0.00250662827463),
            # track_offset so small that (x - c) / h overflows to infinity.
            ((0.0, 1.0, 0.001), 20.0, 1e-310, -0.00012564712213),
        ],
        ids=["collapsed-bounds", "overflowing-amplitude", "overflowing-offset"],
    )
    def test_density_potential_survives_extreme_scales(
        self,
        params: tuple[float, float, float],
        clock_position: float,
        track_offset: float,
        expected: float,
    ) -> None:
        """Extreme but finite states must stay computable, not go to 0/inf/NaN.

        Each of these is representable and integrable; a quadrature that leans on
        ``arcsinh((x - c) / h)`` alone returns exactly zero, ``-inf`` and ``NaN``
        for them respectively.
        """
        ca = ClockArray(
            positions=np.array([[clock_position]]), track_offset=track_offset
        )

        with warnings.catch_warnings():
            warnings.simplefilter("error")
            potential, converged = _density_potential_batch(
                np.array([params]), ca, 10.0, 200
            )

        assert converged.all()
        assert np.isfinite(potential).all()
        np.testing.assert_allclose(potential[0, 0], expected, rtol=1e-9)

    def test_density_batch_shape(self) -> None:
        """Batch output should have correct shape."""
        ca = self._make_clock_array()
        params_batch = np.array(
            [
                [0.0, 1.0, 0.01],
                [1.0, 2.0, 0.01],
                [-1.0, 0.5, 0.01],
                [2.0, 3.0, 0.005],
            ]
        )
        result = clock_rates_density_gaussian_batch(params_batch, ca)
        assert result.shape == (4, 5)

    @pytest.mark.parametrize(
        ("params", "message"),
        [
            (np.array([[0.0, 1.0, 0.01]]), "params must be 1-D"),
            (np.array([0.0, 1.0]), "exactly three"),
            (np.array([0.0, 0.0, 0.01]), "sigma must be positive"),
            (np.array([0.0, 1.0, -0.01]), "amplitude must be nonnegative"),
            (np.array([0.0, np.inf, 0.01]), "finite"),
        ],
    )
    def test_scalar_rejects_invalid_parameters(
        self, params: np.ndarray, message: str
    ) -> None:
        with pytest.raises(ValueError, match=message):
            clock_rates_density_gaussian(params, self._make_clock_array())

    @pytest.mark.parametrize(
        ("params", "message"),
        [
            (np.array([0.0, 1.0, 0.01]), "params_batch must be 2-D"),
            (np.ones((2, 2)), "exactly three"),
            (np.array([[0.0, -1.0, 0.01]]), "sigma must be positive"),
            (np.array([[0.0, 1.0, -0.01]]), "amplitude must be nonnegative"),
            (np.array([[0.0, 1.0, np.nan]]), "finite"),
        ],
    )
    def test_batch_rejects_invalid_parameters(
        self, params: np.ndarray, message: str
    ) -> None:
        with pytest.raises(ValueError, match=message):
            clock_rates_density_gaussian_batch(params, self._make_clock_array())

    def test_density_requires_positive_track_offset(self) -> None:
        clocks = ClockArray(np.array([[0.0]]), track_offset=0.0)
        with pytest.raises(ValueError, match="track_offset must be positive"):
            clock_rates_density_gaussian(np.array([0.0, 1.0, 0.01]), clocks)

    @pytest.mark.parametrize("limit", [0.0, -1.0, np.inf])
    def test_density_requires_positive_finite_integration_limit(
        self, limit: float
    ) -> None:
        with pytest.raises(ValueError, match="integration_limit"):
            clock_rates_density_gaussian(
                np.array([0.0, 1.0, 0.01]),
                self._make_clock_array(),
                integration_limit=limit,
            )

    @pytest.mark.parametrize("n_quad", [True, 1, 2.5])
    def test_density_batch_requires_integer_quadrature_count(
        self, n_quad: object
    ) -> None:
        with pytest.raises(ValueError, match="n_quad"):
            clock_rates_density_gaussian_batch(
                np.array([[0.0, 1.0, 0.01]]),
                self._make_clock_array(),
                n_quad=n_quad,
            )

    def test_density_scalar_and_batch_reject_same_invalid_domain(self) -> None:
        params = np.array([0.0, 2.0, 0.1])
        with pytest.raises(PhysicsDomainError, match="weak-field"):
            clock_rates_density_gaussian(params, self._make_clock_array())
        with pytest.raises(PhysicsDomainError, match="weak-field"):
            clock_rates_density_gaussian_batch(
                params.reshape(1, 3), self._make_clock_array()
            )

    @pytest.mark.parametrize("sigma", [1e308, 1e307, 1e306])
    def test_density_scalar_rejects_extreme_finite_width_without_warning(
        self, sigma: float
    ) -> None:
        params = np.array([0.0, sigma, 0.01])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="integration bounds"):
                clock_rates_density_gaussian(params, self._make_clock_array())

    @pytest.mark.parametrize("sigma", [1e308, 1e307, 1e306])
    def test_density_batch_rejects_extreme_finite_width_without_warning(
        self, sigma: float
    ) -> None:
        params = np.array([[0.0, sigma, 0.01]])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="integration bounds"):
                clock_rates_density_gaussian_batch(params, self._make_clock_array())

    def test_density_scalar_rejects_extreme_finite_amplitude_without_warning(
        self,
    ) -> None:
        params = np.array([0.0, 1.0, 1e308])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="density quadrature"):
                clock_rates_density_gaussian(params, self._make_clock_array())

    def test_density_batch_rejects_extreme_finite_amplitude_without_warning(
        self,
    ) -> None:
        params = np.array([[0.0, 1.0, 1e308]])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(
                PhysicsDomainError, match="density (potential|quadrature)"
            ):
                clock_rates_density_gaussian_batch(params, self._make_clock_array())

    @pytest.mark.parametrize(
        ("params", "track_offset"),
        [
            ([0.0, 1.0, 0.01], 1.35e154),
            ([0.0, 1.0, 1e150], 1e155),
            ([0.0, 1e155, 0.01], 1e155),
        ],
        ids=["threshold-1.35e154", "large-offset-1e155", "scaled-1e155"],
    )
    def test_density_public_models_reject_overflowing_track_offset_without_warning(
        self, params: list[float], track_offset: float
    ) -> None:
        """Overflowing ``track_offset`` must raise ``PhysicsDomainError``.

        Python's ``float ** 2`` bypasses ``np.errstate`` and raised a bare
        ``OverflowError`` from about ``1.35e154`` up in both public functions.
        """
        ca = ClockArray(positions=np.array([[0.0]]), track_offset=track_offset)
        scalar_params = np.array(params, dtype=float)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="integration bounds"):
                clock_rates_density_gaussian(scalar_params, ca)
            with pytest.raises(PhysicsDomainError, match="integration bounds"):
                clock_rates_density_gaussian_batch(scalar_params[np.newaxis], ca)

    def test_density_public_models_keep_collapsed_bounds_rejected(self) -> None:
        """Fixing the ``OverflowError`` must not widen the accepted bounds domain."""
        ca = ClockArray(positions=np.array([[0.0]]), track_offset=1.0)
        params = np.array([1.5, 1e-18, 0.01])
        with pytest.raises(PhysicsDomainError, match="integration bounds"):
            clock_rates_density_gaussian(params, ca)
        with pytest.raises(PhysicsDomainError, match="integration bounds"):
            clock_rates_density_gaussian_batch(params[np.newaxis], ca)

    def test_density_public_models_survive_underflow_errstate_raise(self) -> None:
        """Underflowing squared ``track_offset`` must not raise under ``under='raise'``.

        Squaring ``track_offset`` via ``np.square`` in ``_density_integration_bounds``
        triggers NumPy underflow when ``track_offset <= 1e-154`` unless local
        error-state handling ignores underflow, and the scalar ``sinh`` branch
        must likewise tolerate subnormal ``amplitude * value``.
        """
        ca_far = ClockArray(positions=np.array([[20.0]]), track_offset=1e-200)
        params_far = np.array([0.0, 1.0, 0.001])
        # Independent 80-digit Decimal 48-point composite Gauss-Legendre
        # reference over z in [-10, 10] split at {-6, -2, -1, 0, 1, 2, 6}
        # (10 vs 20 uniform panels agree to 1.6e-79).
        expected_far = 0.9998743449832780

        ca_tiny_amp = ClockArray(positions=np.array([[0.0]]), track_offset=1.0)
        params_tiny_amp = np.array([0.0, 1.0, 1e-320])

        with np.errstate(under="raise"):
            scalar_far = clock_rates_density_gaussian(params_far, ca_far)
            batch_far = clock_rates_density_gaussian_batch(
                params_far[np.newaxis], ca_far
            )
            scalar_tiny_amp = clock_rates_density_gaussian(params_tiny_amp, ca_tiny_amp)

        assert scalar_far[0] == pytest.approx(expected_far, rel=1e-12, abs=0.0)
        assert batch_far[0, 0] == pytest.approx(expected_far, rel=1e-10, abs=0.0)
        np.testing.assert_array_equal(scalar_tiny_amp, np.array([1.0]))

    @pytest.mark.parametrize(
        ("params", "clock", "track_offset", "integration_limit"),
        [
            # Large integration_limit: old scalar missed the Gaussian core
            # (silently returning ~1.0 from ~2,700 up for A=0.03, and at 2,600
            # for A=0.01).
            ([0.0, 1.0, 0.03], 0.0, 1.0, 2700.0),
            ([0.0, 1.0, 0.03], 0.0, 1.0, 1e4),
            ([0.0, 1.0, 0.03], 0.0, 1.0, 1e5),
            # Small h/sigma with clock at centre or dyadic fraction: old scalar
            # bisected onto the clock and returned 64-98% low with abserr=0.
            ([0.0, 1.0, 6.4099e-4], 0.0, 1e-20, 10.0),
            ([0.0, 1e20, 6.4099e-4], 0.0, 1.0, 10.0),
            ([0.0, 1.0, 5.3105e-3], 2.5, 1e-50, 10.0),
            ([0.0, 1e153, 1e-4], 0.0, 1.0, 10.0),
            # h <= 1e-160: squaring h underflowed and accepted strong field.
            ([0.0, 2e-165, 21.0], 0.0, 2e-162, 10.0),
            # Large coordinate: old scalar raised quadrature failure instead of
            # evaluating the profile and enforcing the weak-field bound.
            ([1e15, 1.0, 0.1575], 1e15 + 8.0, 1e-4, 10.0),
            # Clock half a ULP inside a short truncation edge: rounding
            # clock_position - mu erased the endpoint distance.
            ([-1.0, 1.0, 0.001], -(2.0**-54), 1e-30, 1.0),
            ([1.0, 1.0, 0.001], 2.0**-54, 1e-30, 1.0),
            # Subnormal intermediate widths corrupt both smooth and sinh paths.
            ([0.0, 1e-160, 4e161], 0.0, 1e-160, 7e-164),
            ([0.0, 5e-324, 0.0255], 0.0, 5e-324, 2.375),
            # Extreme smooth-branch scaling (A > 1e290, half_width / r < 1e-290).
            ([0.0, 1e-305, 3e304], 0.0, 10.0, 10.0),
        ],
        ids=[
            "wide-limit-2700",
            "wide-limit-1e4",
            "wide-limit-1e5",
            "dyadic-centre-h1e-20",
            "large-sigma-1e20",
            "dyadic-2.5-h1e-50",
            "extreme-sigma-1e153",
            "underflow-h2e-162",
            "large-coordinate-1e15",
            "truncation-edge-right-half-ulp",
            "truncation-edge-left-half-ulp",
            "subnormal-half-width-smooth",
            "subnormal-sigma-sinh",
            "extreme-scale-smooth-strong",
        ],
    )
    def test_density_scalar_rejects_strong_field_across_extreme_regimes(
        self,
        params: list[float],
        clock: float,
        track_offset: float,
        integration_limit: float,
    ) -> None:
        """Every strong-field failure mode must be rejected on weak-field grounds."""
        ca = ClockArray(positions=np.array([[clock]]), track_offset=track_offset)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="weak-field"):
                clock_rates_density_gaussian(
                    np.array(params, dtype=float),
                    ca,
                    integration_limit=integration_limit,
                )

    @pytest.mark.parametrize(
        ("params", "clock", "track_offset", "integration_limit", "expected_rate"),
        [
            # Independent references computed without sharing code with
            # clocks.physics: convert float64 inputs to exact rationals
            # (fractions.Fraction) then 80-digit Decimal, clip L at 30 sigma
            # (where exp(-450) < 1e-195), and apply 48-point composite
            # Gauss-Legendre quadrature:
            # - When gap^2 + h^2 >= (L * sigma)^2 (smooth kernel), integrate
            #   directly in z = (x - mu) / sigma over [-L, L] split at z_c and
            #   Gaussian marks {-12, -6, -2, -1, 0, 1, 2, 6, 12} inside (-L, L).
            # - Otherwise (sharp kernel), substitute x - c = h * sinh(u) over
            #   [asinh((-L*sigma - (c - mu))/h), asinh((L*sigma - (c - mu))/h)]
            #   split at u = 0 and the images u(z_m) of those Gaussian marks
            #   strictly inside the interval.
            # Each subinterval is divided into P uniform panels; P = 10 vs
            # P = 20 agree to < 2e-18 relative for every case below except the
            # h = 1e-310 cases (up to 5e-14 there), for which P = 20 vs P = 40
            # agree to < 1e-18. Centred L >= 10
            # cases are additionally cross-checked against Phi = -A * exp(eta^2/4) *
            # K_0(eta^2/4) (via scipy.special.k0e, or its small-eta asymptotic
            # -A * (3*ln 2 - gamma - 2*ln eta)).
            ([1.5, 2.0, 0.01], 0.0, 1.0, 10.0, 0.9722941909941242),
            ([1.5, 2.0, 0.01], -6.0, 1.0, 10.0, 0.9927655505954501),
            ([0.0, 1.0, 0.01], 0.0, 1.0, 2600.0, 0.9800067974397059),
            ([0.0, 1.0, 0.01], 0.0, 1.0, 1e4, 0.9800067974397059),
            ([0.0, 1.0, 0.01], 0.0, 1.0, 1e40, 0.9800067974397059),
            ([0.0, 1.0, 2e-4], 0.0, 1e-20, 10.0, 0.9811002742642486),
            ([0.0, 1e20, 2e-4], 0.0, 1.0, 10.0, 0.9811002742642486),
            ([0.0, 1.0, 1e-3], 2.5, 1e-50, 10.0, 0.9886367597085219),
            ([0.0, 1.0, 1e-4], 0.625, 1e-25, 10.0, 0.9903250159099445),
            ([0.0, 1e153, 1e-5], 0.0, 1.0, 10.0, 0.9929139613850441),
            (
                [1.0, 1e-17, 0.01 / (1e-17 * np.sqrt(2.0 * np.pi))],
                1.0,
                1.0,
                10.0,
                float(np.sqrt(0.98)),
            ),
            ([0.0, 2e-165, 10.0], 0.0, 2e-162, 10.0, 0.9746114403051127),
            ([0.0, 1.0, 5e-4], 0.3, 1e-10, 10.0, 0.9769601930605016),
            ([1e15, 1.0, 0.05], 1e15 + 8.0, 1e-4, 10.0, 0.9839474575910589),
            ([0.0, 1.0, 1e-5], 0.0, 1e-310, 10.0, 0.9856053471493234),
            ([0.0, 1.0, 4.3e-8], 0.3, 1e-5, 10.0, 0.9999989879460841),
            # Short integration limits (pins l_eff < 10 in both branches).
            ([0.0, 1.0, 0.01], 0.0, 1.0, 0.5, 0.9907076268158340),
            ([0.0, 1.0, 0.005], 0.0, 0.1, 0.5, 0.9771764085235525),
            # Exterior clocks in the sinh branch, moderate u1 <= 20 (both sides).
            ([0.0, 1.0, 0.01], 2.5, 0.1, 2.0, 0.9885999038699406),
            ([0.0, 1.0, 0.01], -2.5, 0.1, 2.0, 0.9885999038699406),
            # Exterior clocks in the sinh branch with u1 > 20 (pins w_lo = log(s1/s2)).
            ([0.0, 1.0, 0.01], 2.5, 1e-12, 2.0, 0.9885718639800671),
            ([0.0, 1.0, 0.01], -2.5, 1e-12, 2.0, 0.9885718639800671),
            # Extreme smooth-branch scaling (A > 1e290, half_width / r < 1e-290).
            ([0.0, 1e-305, 1e303], 0.0, 10.0, 10.0, 0.9974902222331495),
            ([0.0, 1e-160, 1.5e308], 0.0, 1e153, 0.11, 0.9999967066375154),
            # Deep flat-log-tail regime (w_lo < -1000, pins flat-tail split).
            ([0.0, 1e150, 0.1], 12e150, 1e-310, 25.0, 0.9787371854440061),
        ],
        ids=[
            "demo-truth-c0",
            "demo-truth-c-6",
            "wide-limit-2600",
            "wide-limit-1e4",
            "wide-limit-1e40",
            "dyadic-centre-h1e-20",
            "large-sigma-1e20",
            "dyadic-2.5-h1e-50",
            "dyadic-0.625-h1e-25",
            "extreme-sigma-1e153",
            "mu1-sigma1e-17",
            "underflow-h2e-162",
            "loud-band-h1e-10",
            "large-coordinate-1e15",
            "asinh-overflow-h1e-310",
            "small-phi-moderate-h",
            "short-limit-0.5-smooth",
            "short-limit-0.5-sinh",
            "exterior-right-moderate",
            "exterior-left-moderate",
            "exterior-right-u1-gt-20",
            "exterior-left-u1-gt-20",
            "extreme-scale-smooth-weak",
            "extreme-subnormal-hw-over-r",
            "flat-log-tail-clock12",
        ],
    )
    def test_density_scalar_matches_independent_references_across_regimes(
        self,
        params: list[float],
        clock: float,
        track_offset: float,
        integration_limit: float,
        expected_rate: float,
    ) -> None:
        """Scalar rates and delays must match independent references accurately."""
        ca = ClockArray(positions=np.array([[clock]]), track_offset=track_offset)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            rate = float(
                clock_rates_density_gaussian(
                    np.array(params, dtype=float),
                    ca,
                    integration_limit=integration_limit,
                )[0]
            )

        expected_delay = 1.0 - expected_rate
        actual_delay = 1.0 - rate
        assert rate == pytest.approx(expected_rate, rel=1e-12, abs=0.0)
        assert actual_delay == pytest.approx(expected_delay, rel=1e-10, abs=0.0)

    @pytest.mark.parametrize("track_offset", [1e-200, 1e-310])
    def test_density_scalar_zero_amplitude_at_tiny_track_offset_returns_one(
        self, monkeypatch: pytest.MonkeyPatch, track_offset: float
    ) -> None:
        """Zero amplitude must return exact rate 1.0 without invoking quadrature."""
        import scipy.integrate

        def _forbid_quad(*args: object, **kwargs: object) -> object:
            raise AssertionError("quad should not run for zero amplitude")

        monkeypatch.setattr(scipy.integrate, "quad", _forbid_quad)
        ca = ClockArray(positions=np.array([[0.0]]), track_offset=track_offset)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            rates = clock_rates_density_gaussian(np.array([0.0, 1.0, 0.0]), ca)
        np.testing.assert_array_equal(rates, np.array([1.0]))

    @pytest.mark.parametrize("sigma", [1e-12, 1e-15])
    def test_density_scalar_width_to_zero_matches_point_mass_at_nonzero_mu(
        self, sigma: float
    ) -> None:
        """Shrinking ``sigma`` at nonzero ``mu`` must preserve the point-mass limit."""
        positions = np.array([[0.0], [1.5], [3.0]])
        ca = ClockArray(positions=positions, track_offset=1.0)
        total_mass = 0.02
        amplitude = total_mass / (sigma * np.sqrt(2.0 * np.pi))
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            rates = clock_rates_density_gaussian(np.array([1.5, sigma, amplitude]), ca)
        # Independent closed-form point-mass rate sqrt(1 - 2*M / hypot(x - mu, h)),
        # also cross-checked against clocks.physics.clock_rates for consistency.
        analytic_expected = np.sqrt(
            1.0 - 2.0 * total_mass / np.hypot(positions[:, 0] - 1.5, 1.0)
        )
        np.testing.assert_allclose(rates, analytic_expected, rtol=1e-12, atol=1e-12)
        point_model_expected = clock_rates(
            MassConfig(positions=np.array([[1.5]]), masses=np.array([total_mass])),
            ca,
        )
        np.testing.assert_allclose(rates, point_model_expected, rtol=1e-12, atol=1e-12)

    @pytest.mark.parametrize(
        "fake_return",
        [
            (0.01, 1e-13, {}, "maximum subdivisions reached"),
            (0.01, 1e-5, {}),
            (0.0, 0.0, {}),
            (-0.01, 0.0, {}),
            (np.nan, 0.0, {}),
        ],
        ids=[
            "four-tuple-message",
            "large-error-estimate",
            "zero-value-positive-amplitude",
            "negative-value",
            "nan",
        ],
    )
    def test_density_scalar_refuses_untrusted_quadrature_output(
        self, monkeypatch: pytest.MonkeyPatch, fake_return: tuple[object, ...]
    ) -> None:
        """Scalar quadrature must check both tuple length and error/value validity."""
        import scipy.integrate

        monkeypatch.setattr(
            scipy.integrate, "quad", lambda *args, **kwargs: fake_return
        )
        ca = ClockArray(positions=np.array([[0.0]]), track_offset=1.0)
        with pytest.raises(PhysicsDomainError, match="density quadrature"):
            clock_rates_density_gaussian(np.array([0.0, 1.0, 0.01]), ca)

    @pytest.mark.parametrize(
        ("mu", "inside_clock", "outside_clock"),
        [
            (-1.0, -(2.0**-54), 2.0**-54),
            (1.0, 2.0**-54, -(2.0**-54)),
        ],
        ids=["upper-truncation-edge", "lower-truncation-edge"],
    )
    def test_density_scalar_preserves_truncation_edge_geometry(
        self, mu: float, inside_clock: float, outside_clock: float
    ) -> None:
        """Half-ULP displacements across a truncation edge must not round away.

        With ``params = [±1, 1, 0.001]``, ``track_offset = 1e-30``, and
        ``integration_limit = 1``, float64 ``clock - mu`` rounds all three
        clocks ``-2**-54``, ``0``, and ``+2**-54`` to the same offset ``±1.0``.
        Exact endpoint distances give potentials ``-0.06307682193`` (strong
        field), ``-0.04346116415`` (rate ``0.9555509780721149``), and
        ``-0.02384550637`` (rate ``0.9758632010963161``).
        """
        params = np.array([mu, 1.0, 0.001])
        ca_inside = ClockArray(positions=np.array([[inside_clock]]), track_offset=1e-30)
        ca_edge = ClockArray(positions=np.array([[0.0]]), track_offset=1e-30)
        ca_outside = ClockArray(
            positions=np.array([[outside_clock]]), track_offset=1e-30
        )

        with warnings.catch_warnings():
            warnings.simplefilter("error")
            with pytest.raises(PhysicsDomainError, match="weak-field"):
                clock_rates_density_gaussian(params, ca_inside, integration_limit=1.0)
            rate_edge = float(
                clock_rates_density_gaussian(params, ca_edge, integration_limit=1.0)[0]
            )
            rate_outside = float(
                clock_rates_density_gaussian(params, ca_outside, integration_limit=1.0)[
                    0
                ]
            )

        assert rate_edge == pytest.approx(0.9555509780721149, rel=1e-12, abs=0.0)
        assert rate_outside == pytest.approx(0.9758632010963161, rel=1e-12, abs=0.0)

    def test_density_scalar_handles_subnormal_intermediate_widths(self) -> None:
        """Subnormal ``limit * sigma`` and ``sigma`` must not corrupt either branch."""
        # Normal inputs whose product limit * sigma (~7e-324) is subnormal.
        ca_smooth = ClockArray(positions=np.array([[0.0]]), track_offset=1e-160)
        rate_smooth = float(
            clock_rates_density_gaussian(
                np.array([0.0, 1e-160, 1e161]),
                ca_smooth,
                integration_limit=7e-164,
            )[0]
        )
        assert rate_smooth == pytest.approx(0.9859006035092990, rel=1e-12, abs=0.0)

        # Subnormal sigma = h = 5e-324 in the sinh branch.
        ca_sinh = ClockArray(positions=np.array([[0.0]]), track_offset=5e-324)
        rate_sinh = float(
            clock_rates_density_gaussian(
                np.array([0.0, 5e-324, 0.01]),
                ca_sinh,
                integration_limit=2.375,
            )[0]
        )
        assert rate_sinh == pytest.approx(0.9801635103505698, rel=1e-12, abs=0.0)

    @pytest.mark.parametrize("clock", [1e-200, -1e-200])
    def test_density_scalar_survives_underflowing_gaussian_breakpoint(
        self, clock: float
    ) -> None:
        """A tiny ``(z_mark - clock_z) / s2_z`` breakpoint must not raise ValueError."""
        ca = ClockArray(positions=np.array([[clock]]), track_offset=1.0)
        params = np.array([0.0, 1e123, 1e-5])
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            rate = float(clock_rates_density_gaussian(params, ca)[0])
        assert rate == pytest.approx(0.9943043984740959, rel=1e-12, abs=0.0)
        assert (1.0 - rate) == pytest.approx(
            1.0 - 0.9943043984740959, rel=1e-10, abs=0.0
        )

    def test_density_scalar_refuses_weak_field_boundary_uncertainty(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Potentials whose uncertainty overlaps ``|2 Phi| = 0.1`` must be refused."""
        import scipy.integrate

        # Demo-box sinh-branch threshold case: exact Phi = -0.05000000000000001613...
        # rounds slightly inside -0.05 while quadrature uncertainty exceeds the gap.
        ca_sinh = ClockArray(positions=np.array([[0.0]]), track_offset=1.0)
        with pytest.raises(PhysicsDomainError, match="uncertainty overlaps"):
            clock_rates_density_gaussian(
                np.array([0.0, 4.96, 0.0105191357268094]), ca_sinh
            )

        # Smooth-branch threshold cases (exact Phi = -0.05 - 5.79e-18 and
        # -0.05 + 1.14e-18, both within quadrature error of -0.05).
        ca_smooth = ClockArray(positions=np.array([[0.0]]), track_offset=10.0)
        with pytest.raises(PhysicsDomainError, match="weak-field"):
            clock_rates_density_gaussian(
                np.array([0.0, 1.0, 0.20045173435980812]), ca_smooth
            )
        with pytest.raises(PhysicsDomainError, match="uncertainty overlaps"):
            clock_rates_density_gaussian(
                np.array([0.0, 1.0, 0.20045173435980809]), ca_smooth
            )

        # |Phi| = 0.0499999999999784 sits 2.1608e-14 inside the cutoff with an
        # uncertainty of 2.1611e-14, yet |Phi| + uncertainty rounds to exactly
        # 0.05; the refusal must not depend on that rounding.
        with pytest.raises(PhysicsDomainError, match="uncertainty overlaps"):
            clock_rates_density_gaussian(
                np.array([0.0, 2.0, 0.016239791856464125]), ca_sinh
            )

        # Safely inside the weak field (gap 1.27e-10 >> uncertainty ~ 1.7e-14).
        safe_rate = float(
            clock_rates_density_gaussian(np.array([0.0, 4.96, 0.0105191357]), ca_sinh)[
                0
            ]
        )
        assert safe_rate == pytest.approx(0.9486832981848384, rel=1e-12, abs=0.0)

        # Quadrature error (not just rounding floor) must trigger refusal when
        # it crosses 0.05 while still passing the relative tolerance gate.
        ca_quad = ClockArray(positions=np.array([[0.0]]), track_offset=0.1)
        monkeypatch.setattr(
            scipy.integrate,
            "quad",
            lambda *args, **kwargs: (2.499999999, 2e-9, {}),
        )
        with pytest.raises(PhysicsDomainError, match="uncertainty overlaps"):
            clock_rates_density_gaussian(np.array([0.0, 1.0, 0.01]), ca_quad)

        # Rounding floor alone must also refuse a zero-abserr estimate within
        # float64 rounding distance of the cutoff (both sinh and smooth paths).
        monkeypatch.setattr(
            scipy.integrate,
            "quad",
            lambda *args, **kwargs: (2.499999999999999, 0.0, {}),
        )
        with pytest.raises(PhysicsDomainError, match="uncertainty overlaps"):
            clock_rates_density_gaussian(np.array([0.0, 1.0, 0.01]), ca_quad)

        # Smooth-branch quadrature error and rounding floor checks.
        monkeypatch.setattr(
            scipy.integrate,
            "quad",
            lambda *args, **kwargs: (0.9999999996, 8e-10, {}),
        )
        with pytest.raises(PhysicsDomainError, match="uncertainty overlaps"):
            clock_rates_density_gaussian(np.array([0.0, 1.0, 0.05]), ca_smooth)

        monkeypatch.setattr(
            scipy.integrate,
            "quad",
            lambda *args, **kwargs: (0.9999999999999996, 0.0, {}),
        )
        with pytest.raises(PhysicsDomainError, match="uncertainty overlaps"):
            clock_rates_density_gaussian(np.array([0.0, 1.0, 0.05]), ca_smooth)

    @pytest.mark.parametrize(("steps", "refused"), [(-1, False), (0, False), (1, True)])
    def test_density_scalar_boundary_comparison_is_exact(
        self, monkeypatch: pytest.MonkeyPatch, steps: int, refused: bool
    ) -> None:
        """Uncertainty one float step below, equal to, or above the gap.

        The physical regression above depends on quadrature rounding; this pins
        the comparison itself. At |Phi| = 0.05 - 2**-40 the sum |Phi| + uncertainty
        rounds onto 0.05 for every uncertainty near the gap, so only an exact
        comparison separates the three cases. Equality reaches the cutoff without
        crossing it and is accepted, as ``|2 Phi| = 0.1`` itself is.
        """
        import clocks.physics as physics

        magnitude = 0.05 - 2.0**-40
        gap = 0.05 - magnitude
        uncertainty = gap
        for _ in range(abs(steps)):
            uncertainty = np.nextafter(uncertainty, np.inf if steps > 0 else 0.0)
        monkeypatch.setattr(
            physics,
            "_scalar_density_potential",
            lambda *args: (-magnitude, float(uncertainty)),
        )
        ca = ClockArray(positions=np.array([[0.0]]), track_offset=1.0)
        params = np.array([0.0, 1.0, 0.01])
        if refused:
            with pytest.raises(PhysicsDomainError, match="uncertainty overlaps"):
                clock_rates_density_gaussian(params, ca)
        else:
            rate = float(clock_rates_density_gaussian(params, ca)[0])
            assert rate == pytest.approx(np.sqrt(1.0 - 2.0 * magnitude), rel=1e-15)

    def test_asinh_ratio_asymptotic_branch_matches_logarithmic_formula(self) -> None:
        """Overflowing ratios must use ``sign(d) * (log(2) + log|d| - log(h))``.

        With ``displacement = ±10`` and ``track_offset = 1e-310``, ``d / h``
        overflows float64 to ``±inf`` so the asymptotic branch runs. Both its
        value (including the ``log(2)`` term) and sign are pinned here, and
        continuity across the float64 overflow edge is checked.
        """
        displacements = np.array([10.0, -10.0])
        track_offset = 1e-310
        expected = np.array([1.0, -1.0]) * (
            np.log(2.0) + np.log(10.0) - np.log(track_offset)
        )
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            actual = _asinh_ratio(displacements, track_offset)

        np.testing.assert_allclose(actual, expected, rtol=1e-14, atol=0.0)

        # Continuity across the finite-ratio overflow threshold (~1.8e308).
        below = _asinh_ratio(np.array([1.0e307]), 1.0)
        above = _asinh_ratio(np.array([1.0e300]), 1.0e-10)
        # ratio is 1e307 vs 1e310 -> difference must equal 3 * ln(10).
        np.testing.assert_allclose(
            above - below, 3.0 * np.log(10.0), rtol=1e-14, atol=0.0
        )

    def test_density_peak_pins_asinh_ratio_asymptotic_branch(self) -> None:
        """A centred clock at ``h = 1e-310`` relies on the asymptotic branch.

        With the clock on the Gaussian centre, the analytic peak carries almost
        the entire potential; zeroing the logarithmic fallback flips the
        potential's sign to ``+4.49e-5`` and dropping ``log(2)`` shifts it by
        ``1.39e-5`` (~0.1%). Independent reference: analytic Bessel ``K_0``
        asymptotic ``-A * (3*ln(2) - gamma - 2*ln(h/sigma))`` and 80-digit
        Decimal 48-point composite Gauss-Legendre in ``u = arcsinh(x / h)``
        over ``[-arcsinh(10/h), arcsinh(10/h)]`` split at ``u = 0`` and
        ``arcsinh(±{1, 2, 6} / h)`` (20 vs 40 uniform panels per subinterval
        agree to ``8.2e-19``, matching the Bessel asymptotic to ``2.8e-26``)
        both give ``-0.014291049835330867``, rate ``0.9856053471493234``.
        """
        ca = ClockArray(positions=np.array([[0.0]]), track_offset=1e-310)
        params = np.array([[0.0, 1.0, 1e-5]])

        with warnings.catch_warnings():
            warnings.simplefilter("error")
            potential, converged = _density_potential_batch(params, ca, 10.0, 200)
            rates = clock_rates_density_gaussian_batch(params, ca)

        assert bool(converged[0, 0])
        assert potential[0, 0] == pytest.approx(-0.014291049835330868, rel=1e-9)
        assert rates[0, 0] == pytest.approx(0.9856053471493234, rel=1e-9)

    @pytest.mark.parametrize(
        ("label", "params", "clock", "offset", "limit", "n_quad", "expected_match"),
        [
            (
                "nondefault-coarse",
                [0.2, 1.0, 0.0034],
                0.0,
                0.001,
                6.0,
                5,
                "density quadrature did not converge",
            ),
            (
                "nondefault-wide-offset",
                [2.8, 1.0, 0.05458],
                0.0,
                1.08,
                6.0,
                15,
                "density quadrature did not converge",
            ),
            (
                "default-settings",
                [0.0, 1.0, 0.000286],
                0.7542139006700481,
                1e-50,
                10.0,
                200,
                "weak-field",
            ),
        ],
    )
    def test_density_batch_never_accepts_what_the_reference_rejects(
        self,
        label: str,
        params: list[float],
        clock: float,
        offset: float,
        limit: float,
        n_quad: int,
        expected_match: str,
    ) -> None:
        """A grid that cannot resolve the integrand must not certify a state.

        Each of these was measured against two independent references -- adaptive
        quadrature with the log singularity subtracted in closed form, and a
        4,000,001-node ``sinh`` grid, agreeing to 2.2e-16.  In every one the true
        ``|2 Phi|`` exceeds the weak-field limit, so the state must be rejected.
        A fixed grid is entitled to fail here; it is not entitled to return a
        confident wrong number.

        The two routes to that are both exercised: the coarse-``n_quad`` cases
        are refused outright because the settings cannot resolve the profile,
        while the default-settings case is now evaluated accurately and rejected
        on its own merits. Either is correct; certifying it would not be.
        """
        ca = ClockArray(positions=np.array([[clock]]), track_offset=offset)
        values = np.asarray(params, dtype=float)[np.newaxis]

        mask = density_support_mask(
            values,
            clock_array=ca,
            mu_range=(-10.0, 10.0),
            sigma_range=(0.1, 5.0),
            amplitude_range=(1e-6, 0.5),
            integration_limit=limit,
            n_quad=n_quad,
        )
        assert not bool(mask[0]), f"{label}: support mask accepted a rejected state"

        with pytest.raises(PhysicsDomainError, match=expected_match):
            clock_rates_density_gaussian_batch(
                values, ca, integration_limit=limit, n_quad=n_quad
            )

    def test_density_batch_no_longer_depends_on_where_a_node_falls(self) -> None:
        """The same state at two resolutions must give the same verdict.

        This is the case that showed a spacing rule can certify nothing: with
        the peak sampled numerically, ``n_quad=200`` was right to 6.5e-12 purely
        because a node landed 4.45e-4 from the clock, while ``n_quad=400`` put
        the nearest node 0.023 away and returned -0.0023 against a true -0.0500
        -- off by a factor of 22 for the same physics.

        With the peak integrated in closed form, node placement stops mattering:
        both resolutions now agree with the reference to about 3e-5 and both
        reject, the true ``|2 Phi|`` being 0.10002.
        """
        ca = ClockArray(positions=np.array([[0.7542139006700481]]), track_offset=1e-50)
        values = np.array([[0.0, 1.0, 0.000286]])

        for n_quad in (200, 400):
            potential, converged = _density_potential_batch(values, ca, 10.0, n_quad)
            assert bool(converged[0, 0]), f"n_quad={n_quad}"
            assert potential[0, 0] == pytest.approx(-0.050010100607, rel=1e-4)
            assert abs(2.0 * potential[0, 0]) > WEAK_FIELD_LIMIT
            # and the forward model refuses it on weak-field grounds, not
            # because the quadrature could not be trusted
            with pytest.raises(PhysicsDomainError, match="weak-field"):
                clock_rates_density_gaussian_batch(
                    values, ca, integration_limit=10.0, n_quad=n_quad
                )

    def test_density_batch_requires_a_second_opinion_where_a_spike_can_hide(
        self,
    ) -> None:
        """A peak far narrower than the step size must still be integrated.

        This geometry was found by searching 60,000 randomized cases for one
        where a grid agrees with its own refinement to 1e-8 while being wrong by
        8.9e-05 -- both resolutions missing the kernel's peak identically.  Every
        revision that sampled the peak numerically either got it wrong or had to
        refuse it.

        Subtracting the peak and integrating it in closed form removes the
        question: ``track_offset`` is 2.4e-33 here, and the answer is right to
        1.6e-08 against a reference with the singularity subtracted analytically
        and cross-checked against a dense sinh grid.
        """
        params = np.array(
            [[2.2268092007579856, 0.36267764966515176, 0.016122017435951475]]
        )
        ca = ClockArray(
            positions=np.array([[0.24053235159921216]]),
            track_offset=2.4457603407890153e-33,
        )

        potential, converged = _density_potential_batch(params, ca, 10.0, 400)

        assert bool(converged[0, 0])
        assert potential[0, 0] == pytest.approx(-0.00765576925719, rel=1e-6)

    @pytest.mark.parametrize(
        ("label", "params", "clock", "offset", "limit", "n_quad", "expected"),
        [
            # Round 4: refinement errors cancelled, certifying a wrong answer at
            # stock settings. The true |2 Phi| is 0.10000002, so a relative error
            # above ~1e-7 flips the decision.
            (
                "cancellation",
                [0.0, 1.0, 0.008183956592619043],
                0.02516924481471722,
                0.10060301507537686,
                10.0,
                200,
                -0.05000001,
            ),
            # Round 4: at 1e16 the float spacing swallowed the nominal spacing,
            # so the 200- and 399-point grids held the same 11 distinct
            # coordinates and "refine and compare" compared a grid with itself.
            # Integrating displacements from mu rather than absolute x keeps the
            # profile resolved.
            (
                "coordinate stagnation",
                [1e16, 1.0, 0.04014288083333363],
                1.0000000000000002e16,
                1.0,
                10.0,
                200,
                -0.05005,
            ),
        ],
    )
    def test_density_batch_decides_the_cases_refinement_used_to_certify_wrongly(
        self,
        label: str,
        params: list[float],
        clock: float,
        offset: float,
        limit: float,
        n_quad: int,
        expected: float,
    ) -> None:
        """Both of these were certified, and both were wrong.

        Each sits close enough to the weak-field limit that the error decides
        the verdict, and each defeated a different part of the previous scheme.
        Reference values are from adaptive quadrature with the singularity
        subtracted in closed form, cross-checked against a dense sinh grid.
        """
        potential, converged = _density_potential_batch(
            np.array([params]),
            ClockArray(positions=np.array([[clock]]), track_offset=offset),
            limit,
            n_quad,
        )

        assert bool(converged[0, 0]), f"{label}: should be certifiable"
        # 1e-8: the finer grid alone reaches only about 1.5e-7 here, so this
        # also pins the extrapolation that combines the two resolutions.
        assert potential[0, 0] == pytest.approx(expected, rel=1e-8)
        assert abs(2.0 * potential[0, 0]) > WEAK_FIELD_LIMIT, f"{label}: must reject"

    def test_density_batch_refuses_a_grid_too_coarse_for_the_profile(self) -> None:
        """Refinement cannot see a grid that misses the Gaussian entirely.

        With ``integration_limit=50`` and ``n_quad=5`` the spacing is 25 sigma,
        so both resolutions integrate essentially nothing and agree on it. That
        is the one blindness refinement shares across resolutions, so it is
        checked directly from ``integration_limit`` and ``n_quad`` instead --
        sigma cancels, making it a property of the settings alone.

        The true ``|2 Phi|`` here is 0.125, so returning the grid's answer would
        accept a state well outside the weak field.
        """
        ca = ClockArray(positions=np.array([[0.0]]), track_offset=1e-50)
        params = np.array([[40.0, 1.0, 1.0]])

        for n_quad in (5, 15):
            potential, converged = _density_potential_batch(params, ca, 50.0, n_quad)
            assert not bool(converged[0, 0]), f"n_quad={n_quad} should be refused"
            assert np.isnan(potential[0, 0])

        with pytest.raises(
            PhysicsDomainError, match="density quadrature did not converge"
        ):
            clock_rates_density_gaussian_batch(
                params, ca, integration_limit=50.0, n_quad=5
            )

        # Refinement alone rejects the case above, so it does not show what the
        # gate is for. This one it would certify: the grid steps so far past the
        # profile that both resolutions integrate nothing and agree on zero --
        # and zero is comfortably inside the weak field, so it would be
        # accepted. Searching 39,054 gate-blocked geometries found 1,546 like
        # it, every one returning -0.0.
        wide = ClockArray(
            positions=np.array([[-42.09820702043014]]),
            track_offset=1.2867393453997262e-42,
        )
        missed = np.array(
            [[10.685230986848268, 0.9506111715051497, 0.48272280699127507]]
        )
        potential, converged = _density_potential_batch(missed, wide, 2000.0, 3)
        assert not bool(converged[0, 0])
        assert np.isnan(potential[0, 0])

    def test_density_peak_survives_an_offset_that_overflows_the_ratio(self) -> None:
        """``displacement / track_offset`` overflows long before the maths fails.

        At ``track_offset = 1e-310`` a displacement of 10 already divides to
        ``inf``, and the difference of two infinities is NaN -- so the closed
        form has to reach ``asinh`` without forming the ratio. The answer is
        exact here because the clock sits outside the integrated span, leaving
        no singularity in range at all.
        """
        ca = ClockArray(positions=np.array([[20.0]]), track_offset=1e-310)
        params = np.array([[0.0, 1.0, 0.001]])

        with warnings.catch_warnings():
            warnings.simplefilter("error")
            potential, converged = _density_potential_batch(params, ca, 10.0, 200)

        assert bool(converged[0, 0])
        assert potential[0, 0] == pytest.approx(-0.00012564712213, rel=1e-10)

    def test_density_zero_amplitude_is_exactly_zero(self) -> None:
        """An empty profile has no potential, and must not become NaN.

        The split places a node exactly on the clock, where the subtracted
        integrand is ``0 / distance``. Squaring ``track_offset`` to form that
        distance underflows to zero below about 1e-154, making it ``0 / 0``; the
        amplitude then multiplies NaN and the candidate is refused instead of
        being the exactly-known answer.
        """
        ca = ClockArray(positions=np.array([[0.3]]), track_offset=1e-310)
        params = np.array([[0.0, 1.0, 0.0]])

        potential, converged = _density_potential_batch(params, ca, 10.0, 200)

        assert bool(converged[0, 0])
        assert potential[0, 0] == 0.0
        assert not np.isnan(potential[0, 0])


class TestBatchEquivalence3D:
    def test_clock_rates_batch_matches_loop_in_3d(self) -> None:
        rng = np.random.default_rng(7)
        clock_array = ClockArray(
            positions=rng.uniform(-2, 2, size=(9, 3)), track_offset=0.0
        )
        mass_positions = rng.uniform(3, 8, size=(20, 3))
        masses = rng.uniform(0.005, 0.04, size=20)
        batch = clock_rates_batch(mass_positions, masses, clock_array)
        assert batch.shape == (20, 9)
        for i in range(20):
            single = clock_rates(
                MassConfig(
                    positions=mass_positions[i].reshape(1, 3),
                    masses=masses[i : i + 1],
                ),
                clock_array,
            )
            assert np.allclose(batch[i], single)
