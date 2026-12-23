"""Strict weak-field gravitational forward models.

The project uses simulation units where ``G = c = 1`` and deliberately limits
the pedagogical rate map to ``|2 Phi| <= 0.1``.
"""

import math
from collections.abc import Callable
from fractions import Fraction
from numbers import Integral

import numpy as np
from numpy.typing import NDArray

from clocks._validation import finite_float, real_float_array
from clocks.types import ClockArray, MassConfig

WEAK_FIELD_LIMIT = 0.1
_MAX_ABS_POTENTIAL = WEAK_FIELD_LIMIT / 2.0
# Relative agreement required between a grid and its refinement before a
# potential is reported at all. Usually far looser than the error of the
# extrapolated value actually returned -- shipped draws estimate up to 1.3e-4
# while landing within about 1e-8 of a tight reference -- but not a bound on it;
# see _quadrature_converged for where it understates and by how much.
_QUADRATURE_RTOL = 1e-3
# Grid points per sigma below which the profile itself is unresolved and
# refinement compares two equally blind answers.
_MIN_POINTS_PER_SIGMA = 4.0
# Beyond 25 sigma, exp(-0.5 * z^2) <= 1.92e-136 (over 171 orders of magnitude
# above float64 subnormals) and the tail integral over |z| > 25 is below
# 1e-130 of the core for every float64 geometry.
_SCALAR_GAUSS_CUTOFF = 25.0
_SCALAR_QUAD_EPSREL = 1e-12
_SCALAR_QUAD_MAX_RTOL = 1e-9
_SCALAR_QUAD_LIMIT = 200
# Conservative relative rounding floor covering float64 evaluation of
# exp(-0.5 * z^2) up to |z| = 25 (<= 4.5e-14), coordinate conversion, and
# the u > 20 / w <= -50 asymptotic approximations (< 1e-13 combined).
_SCALAR_ROUNDING_RTOL = 2e-13
# For u > 20, the omitted 0.5 * exp(-u) term in sinh(u) = 0.5 * exp(u) is
# below 4.3e-18 relative (< 0.04 float64 ULP), so the sharp-kernel scalar
# integral switches to w = u - u_hi <= 0 to avoid overflowing sinh(u) when
# track_offset / sigma is tiny.
_SCALAR_SINH_ASYMPTOTIC_U = 20.0
# For w <= -50 in the sharp-kernel branch, |clock_z| <= 25 + 1e-20 and
# s2_z <= 50 + 1e-20, so the profile varies by less than 1e-18 relative to
# exp(-0.5 * clock_z^2).
_SCALAR_FLAT_LOG_CUTOFF = -50.0
_SCALAR_GAUSS_MARKS = (-6.0, -2.0, -1.0, 0.0, 1.0, 2.0, 6.0)


class PhysicsDomainError(ValueError):
    """A state lies outside the documented gravitational model."""


def _finite_array(name: str, value: object, *, ndim: int) -> NDArray[np.float64]:
    array = real_float_array(name, value)
    if array.ndim != ndim:
        raise ValueError(f"{name} must be {ndim}-D, got shape {array.shape}")
    if 0 in array.shape:
        raise ValueError(f"{name} must be nonempty")
    if not np.all(np.isfinite(array)):
        raise ValueError(f"{name} must contain only finite values")
    return array


def _nonnegative_float(name: str, value: object) -> float:
    result = finite_float(name, value)
    if result < 0:
        raise ValueError(f"{name} must be nonnegative")
    return result


def _positive_float(name: str, value: object) -> float:
    result = finite_float(name, value)
    if result <= 0:
        raise ValueError(f"{name} must be positive")
    return result


def _validate_spatial_dimensions(
    first_name: str,
    first: NDArray[np.float64],
    second_name: str,
    second: NDArray[np.float64],
) -> None:
    if first.shape[-1] != second.shape[-1]:
        raise ValueError(
            f"{first_name} and {second_name} must have matching spatial dimensions, "
            f"got {first.shape[-1]} and {second.shape[-1]}"
        )


def compute_distances(
    clock_positions: NDArray[np.floating],
    mass_positions: NDArray[np.floating],
    track_offset: float = 0.0,
) -> NDArray[np.float64]:
    """Return the exact clock-to-mass distances with an orthogonal offset."""
    clocks = _finite_array("clock_positions", clock_positions, ndim=2)
    positions = _finite_array("mass_positions", mass_positions, ndim=2)
    offset = _nonnegative_float("track_offset", track_offset)
    _validate_spatial_dimensions("clock_positions", clocks, "mass_positions", positions)
    with np.errstate(over="ignore", invalid="ignore"):
        diff = clocks[:, np.newaxis, :] - positions[np.newaxis, :, :]
        distances = np.sqrt(np.sum(diff**2, axis=-1) + np.square(np.float64(offset)))
    if not np.all(np.isfinite(distances)):
        raise PhysicsDomainError("computed distances must be finite")
    return distances


def gravitational_potential(
    distances: NDArray[np.floating],
    masses: NDArray[np.floating],
) -> NDArray[np.float64]:
    """Return ``Phi_i = -sum_j M_j / r_ij`` without numerical floors."""
    distance_array = _finite_array("distances", distances, ndim=2)
    mass_array = _finite_array("masses", masses, ndim=1)
    if distance_array.shape[1] != mass_array.shape[0]:
        raise ValueError(
            "distances must have one column per mass; "
            f"got {distance_array.shape[1]} columns for {mass_array.shape[0]} masses"
        )
    if np.any(distance_array < 0):
        raise ValueError("distances must be nonnegative")
    if np.any(mass_array < 0):
        raise ValueError("masses must be nonnegative")
    singular = (distance_array == 0.0) & (mass_array[np.newaxis, :] > 0.0)
    if np.any(singular):
        raise PhysicsDomainError("positive mass at zero distance is singular")

    terms = np.zeros_like(distance_array)
    with np.errstate(over="ignore", invalid="ignore"):
        np.divide(
            mass_array[np.newaxis, :],
            distance_array,
            out=terms,
            where=distance_array > 0.0,
        )
        potential = -np.sum(terms, axis=1)
    if not np.all(np.isfinite(potential)):
        raise PhysicsDomainError("computed potential must be finite")
    return potential


def _validate_potential(potential: NDArray[np.float64]) -> None:
    if not np.all(np.isfinite(potential)):
        raise PhysicsDomainError("potential must be finite")
    if np.any(potential > 0.0):
        raise PhysicsDomainError("potential must be nonpositive")
    if np.any(np.abs(potential) > _MAX_ABS_POTENTIAL):
        raise PhysicsDomainError(
            f"weak-field policy requires |2*Phi| <= {WEAK_FIELD_LIMIT}"
        )


def time_dilation_factor(
    potential: NDArray[np.floating],
) -> NDArray[np.float64]:
    """Return exactly ``sqrt(1 + 2 Phi)`` inside the weak-field domain."""
    array = real_float_array("potential", potential)
    if array.ndim != 1:
        raise ValueError(f"potential must be 1-D, got shape {array.shape}")
    if array.size == 0:
        raise ValueError("potential must be nonempty")
    _validate_potential(array)
    return np.sqrt(1.0 + 2.0 * array)


def clock_rates(
    mass_config: MassConfig,
    clock_array: ClockArray,
) -> NDArray[np.float64]:
    """Evaluate one point-mass configuration against a clock array."""
    distances = compute_distances(
        clock_array.positions,
        mass_config.positions,
        clock_array.track_offset,
    )
    return time_dilation_factor(gravitational_potential(distances, mass_config.masses))


def _validate_point_mass_batch_shapes(
    mass_positions: NDArray[np.float64],
    masses: NDArray[np.float64],
    clock_array: ClockArray,
) -> None:
    if mass_positions.shape[:2] != masses.shape:
        raise ValueError(
            "mass_positions and masses must have matching particle and mass "
            f"dimensions, got {mass_positions.shape[:2]} and {masses.shape}"
        )
    _validate_spatial_dimensions(
        "mass_positions", mass_positions, "clock positions", clock_array.positions
    )


def _point_mass_potential_batch(
    mass_positions: NDArray[np.floating],
    masses: NDArray[np.floating],
    clock_array: ClockArray,
) -> tuple[NDArray[np.float64], NDArray[np.bool_]]:
    """Return raw candidate potentials and a no-warning physical-validity mask.

    Unlike public forward functions, candidate invalidity is normal control
    flow here. Shape mismatches still raise because they are programming
    errors; non-finite, negative, singular, and strong-field rows are marked
    invalid.
    """
    positions = np.asarray(mass_positions, dtype=np.float64)
    mass_array = np.asarray(masses, dtype=np.float64)
    if positions.ndim != 3:
        raise ValueError(f"mass_positions must be 3-D, got shape {positions.shape}")
    if mass_array.ndim != 2:
        raise ValueError(f"masses must be 2-D, got shape {mass_array.shape}")
    if 0 in positions.shape or 0 in mass_array.shape:
        raise ValueError("mass_positions and masses must be nonempty")
    _validate_point_mass_batch_shapes(positions, mass_array, clock_array)

    finite_rows = np.all(np.isfinite(positions), axis=(1, 2)) & np.all(
        np.isfinite(mass_array), axis=1
    )
    nonnegative_rows = np.all(mass_array >= 0.0, axis=1)
    clean_positions = np.where(np.isfinite(positions), positions, 0.0)
    clean_masses = np.where(
        np.isfinite(mass_array) & (mass_array >= 0.0), mass_array, 0.0
    )

    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        diff = (
            clock_array.positions[np.newaxis, :, np.newaxis, :]
            - clean_positions[:, np.newaxis, :, :]
        )
        distance = np.sqrt(
            np.sum(diff**2, axis=-1) + np.square(np.float64(clock_array.track_offset))
        )
        singular = (distance == 0.0) & (clean_masses[:, np.newaxis, :] > 0.0)
        terms = np.zeros_like(distance)
        np.divide(
            clean_masses[:, np.newaxis, :],
            distance,
            out=terms,
            where=distance > 0.0,
        )
        potential = -np.sum(terms, axis=2)

    computed_finite_rows = np.all(np.isfinite(distance), axis=(1, 2)) & np.all(
        np.isfinite(potential), axis=1
    )
    potential[~(finite_rows & computed_finite_rows)] = np.nan
    valid = (
        finite_rows
        & nonnegative_rows
        & computed_finite_rows
        & ~np.any(singular, axis=(1, 2))
        & np.all(np.isfinite(potential), axis=1)
        & np.all(potential <= 0.0, axis=1)
        & np.all(np.abs(potential) <= _MAX_ABS_POTENTIAL, axis=1)
    )
    return potential, valid


def _strict_rates_from_point_mass_batch(
    positions: NDArray[np.float64],
    masses: NDArray[np.float64],
    clock_array: ClockArray,
) -> NDArray[np.float64]:
    potential, valid = _point_mass_potential_batch(positions, masses, clock_array)
    if not np.all(valid):
        raise PhysicsDomainError(
            "point-mass state is singular or violates the weak-field policy"
        )
    return np.sqrt(1.0 + 2.0 * potential)


def clock_rates_batch(
    mass_positions: NDArray[np.floating],
    masses: NDArray[np.floating],
    clock_array: ClockArray,
) -> NDArray[np.float64]:
    """Evaluate a batch of single-mass candidates with exact shape checks."""
    positions = _finite_array("mass_positions", mass_positions, ndim=2)
    mass_array = _finite_array("masses", masses, ndim=1)
    if positions.shape[0] != mass_array.shape[0]:
        raise ValueError("mass_positions and masses must contain the same number")
    if positions.shape[1] != clock_array.positions.shape[1]:
        raise ValueError(
            "mass_positions and clock positions must have matching spatial dimensions"
        )
    if np.any(mass_array < 0):
        raise ValueError("masses must be nonnegative")
    return _strict_rates_from_point_mass_batch(
        positions[:, np.newaxis, :], mass_array[:, np.newaxis], clock_array
    )


def clock_rates_batch_multi(
    mass_positions: NDArray[np.floating],
    masses: NDArray[np.floating],
    clock_array: ClockArray,
) -> NDArray[np.float64]:
    """Evaluate a batch of multi-mass candidates with exact shape checks."""
    positions = _finite_array("mass_positions", mass_positions, ndim=3)
    mass_array = _finite_array("masses", masses, ndim=2)
    _validate_point_mass_batch_shapes(positions, mass_array, clock_array)
    if np.any(mass_array < 0):
        raise ValueError("masses must be nonnegative")
    return _strict_rates_from_point_mass_batch(positions, mass_array, clock_array)


def _validate_density_context(
    clock_array: ClockArray, integration_limit: object
) -> float:
    if clock_array.positions.shape[1] != 1:
        raise ValueError("Gaussian density model requires one spatial dimension")
    if clock_array.track_offset <= 0.0:
        raise ValueError("density track_offset must be positive")
    return _positive_float("integration_limit", integration_limit)


def _validate_density_params(value: object, *, batch: bool) -> NDArray[np.float64]:
    name = "params_batch" if batch else "params"
    ndim = 2 if batch else 1
    params = _finite_array(name, value, ndim=ndim)
    if params.shape[-1] != 3:
        raise ValueError(f"{name} must contain exactly three parameters")
    if np.any(params[..., 1] <= 0.0):
        raise ValueError("density sigma must be positive")
    if np.any(params[..., 2] < 0.0):
        raise ValueError("density amplitude must be nonnegative")
    return params


def _gaussian_shape(
    offset_from_mu: NDArray[np.float64],
    sigma: NDArray[np.float64],
) -> NDArray[np.float64]:
    """Return the unit-amplitude Gaussian profile at ``offset_from_mu``.

    Callers pass the displacement from the centre rather than an absolute
    coordinate: reconstructing ``x`` and subtracting ``mu`` afterwards quantises
    the profile to the float spacing at ``mu``, which for ``mu ~ 1e15`` is 0.125
    and destroys the resolution the quadrature depends on.
    """
    z = offset_from_mu / sigma[:, np.newaxis]
    return np.exp(-0.5 * z**2)


def _asinh_ratio(
    displacement: NDArray[np.float64], track_offset: float
) -> NDArray[np.float64]:
    """``arcsinh(displacement / track_offset)``, without forming the ratio.

    ``displacement / track_offset`` overflows for a small enough offset -- at
    ``h = 1e-310`` a displacement of 10 is already ``inf`` -- and the difference
    of two infinities that follows is NaN. For large arguments
    ``arcsinh(x) -> sign(x) * (log 2 + log|x|)``, which splits the ratio into a
    subtraction of logarithms that cannot overflow.
    """
    with np.errstate(over="ignore", invalid="ignore", divide="ignore"):
        ratio = displacement / track_offset
        asymptotic = np.sign(displacement) * (
            np.log(2.0) + np.log(np.abs(displacement)) - np.log(track_offset)
        )
        return np.where(np.isfinite(ratio), np.arcsinh(ratio), asymptotic)


def _smooth_integral_pair(
    params: NDArray[np.float64],
    clock_offset: NDArray[np.float64],
    track_offset: float,
    integration_limit: float,
    intervals: int,
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """The singularity-subtracted integral at ``intervals`` and at twice that.

    ``[f(t) - f(c)] / sqrt((t-c)^2 + h^2)`` has a removable singularity at the
    clock, but not a smooth one: away from ``t = c`` it tends to
    ``f'(c) * sign(t - c)``, so it turns a corner there. A grid that steps over
    the corner is stuck at second order however fine it gets, which is what held
    this to about 1e-5. Splitting at ``t = c`` puts the corner on an endpoint and
    leaves each side smooth.

    The split is branch-free: clipping the clock into the interval collapses the
    unused side to zero width when the clock lies outside it, and a zero-width
    piece integrates to zero on its own.

    Both resolutions come from **one** set of ordinates, because the finer grid
    contains the coarser one's nodes -- every second point is the coarse grid.
    The refinement therefore costs nothing beyond the finer evaluation itself.
    """
    sigma = params[:, 1]
    half_width = integration_limit * sigma
    lower, upper = -half_width, half_width
    at_clock = _gaussian_shape(clock_offset[:, np.newaxis], sigma)[:, 0]
    split = np.clip(clock_offset, lower, upper)
    fractions = np.linspace(0.0, 1.0, 2 * intervals + 1)

    coarse = np.zeros(params.shape[0])
    fine = np.zeros(params.shape[0])
    for piece_lo, piece_hi in ((lower, split), (split, upper)):
        grid = (
            piece_lo[:, np.newaxis] + (piece_hi - piece_lo)[:, np.newaxis] * fractions
        )
        # hypot, not the square root of a sum of squares: ``track_offset**2``
        # underflows to zero below about 1e-154, and the split puts a node
        # exactly on the clock, so the distance there would be 0 and the
        # quotient 0/0.
        integrand = (_gaussian_shape(grid, sigma) - at_clock[:, np.newaxis]) / np.hypot(
            grid - clock_offset[:, np.newaxis], track_offset
        )
        fine = fine + np.trapezoid(integrand, grid, axis=1)
        coarse = coarse + np.trapezoid(integrand[:, ::2], grid[:, ::2], axis=1)
    return coarse, fine


def _closed_form_peak(
    params: NDArray[np.float64],
    clock_offset: NDArray[np.float64],
    track_offset: float,
    integration_limit: float,
) -> NDArray[np.float64]:
    """The part of the integral carrying the kernel's peak, done exactly.

    ``f(c) * integral of 1/sqrt((t-c)^2 + h^2)`` is
    ``f(c) * [asinh((b-c)/h) - asinh((a-c)/h)]`` for any ``h``, however small. No
    grid ever samples this term, which is why no grid has to be placed so as to
    catch a peak of width ``track_offset``.
    """
    sigma = params[:, 1]
    half_width = integration_limit * sigma
    at_clock = _gaussian_shape(clock_offset[:, np.newaxis], sigma)[:, 0]
    return at_clock * (
        _asinh_ratio(half_width - clock_offset, track_offset)
        - _asinh_ratio(-half_width - clock_offset, track_offset)
    )


def _quadrature_converged(
    coarse: NDArray[np.float64], fine: NDArray[np.float64]
) -> NDArray[np.bool_]:
    """Whether refining the grid stopped moving the answer.

    ``fine`` doubles the interval count, so ``|fine - coarse|`` estimates the
    error of ``coarse``, and is usually far larger than the error of what is
    returned. That is the textbook rationale for step halving, and it assumes a
    smoothness this integrand does not always have -- see below.

    Refinement is only an honest estimate because the singularity is gone. When
    the kernel's peak was integrated numerically, two resolutions could miss it
    identically and agree on the same wrong answer; with the peak in closed form
    there is no such feature left to miss.

    It is an estimate and **not a bound**. The error has a first-order
    contribution from the ``track_offset``-wide transition the grid steps over,
    which the second-order extrapolation does not cancel, and it can arrive with
    the opposite sign to the smooth part -- so at particular resolutions the two
    nearly cancel *between* the coarse and fine values and the gap collapses
    while a real error remains. The worst understatement reproduced so far is
    **1771x**: ``sigma=4.752219248552492``, clock offset ``0.246 * sigma``,
    ``track_offset=2.84e-06`` gives an estimate of 1.9e-09 against a true error
    of 3.3e-06.

    Do not read a frequency into this. Three samplings of the same property
    returned 0.72%, 1.17% and 6.66%, and worst factors of 204, 305 and 1771 --
    it depends entirely on where the sample concentrates, so no rate here is a
    property of the method. An earlier version of this docstring also blamed the
    clock being in the convex tails; the 1771x case sits inside the core, where
    the cancellation is between the two integration pieces instead.

    What has held under every sampling is what a caller depends on: the true
    error of a certified result stayed inside ``_QUADRATURE_RTOL``. Largest
    observed across three independent searches, one of them adversarial and
    aimed at the weak-field threshold, over roughly 140,000 certified samples:
    5.05e-4, 5.31e-4 and 4.57e-4 against a tolerance of 1e-3, with medians
    around 1e-9. That margin is why the tolerance is 1e-3 and not something that
    looks tighter.
    """
    with np.errstate(over="ignore", invalid="ignore"):
        difference = np.abs(fine - coarse)
        return (
            np.isfinite(coarse)
            & np.isfinite(fine)
            & (difference <= _QUADRATURE_RTOL * np.abs(fine))
        )


def _density_potential_batch(
    params_batch: NDArray[np.float64],
    clock_array: ClockArray,
    integration_limit: float,
    n_quad: int,
) -> tuple[NDArray[np.float64], NDArray[np.bool_]]:
    """Integrate each Gaussian profile against the clock kernel.

    Returns the potential and, alongside it, whether each entry is trustworthy.
    An entry no grid here could certify comes back as ``nan`` with its flag
    clear, so a caller decides what to do rather than receiving a confident wrong
    number: ``density_support_mask`` rejects such a candidate, and the batch
    forward model raises.

    The kernel's peak is integrated **analytically** rather than sampled:
    :func:`_closed_form_peak` takes ``f(c)`` times the exact integral of the
    kernel, and :func:`_smooth_integral_pair` handles what is left. Earlier
    revisions instead chose between grids according to whether a spacing looked
    fine enough to catch a peak of width ``track_offset``. No fixed grid can be
    relied on to catch it, and the measurement that settles it is that the old
    plain grid was right to 6.5e-12 at ``n_quad = 200`` and wrong by a factor of
    22 at ``n_quad = 400`` for the same state, purely by where a node fell.

    What remains is smooth on the profile's own scale, so **refinement is an
    honest error estimate** -- which it was not while a narrow peak could hide
    between nodes and be missed identically at both resolutions.

    The two resolutions are then combined rather than merely compared. Halving
    the step quarters a second-order error, so ``(4 * fine - coarse) / 3``
    cancels it, and the returned value is typically orders better than the gap
    the certificate is drawn from. That gap is usually loose for the same
    reason -- but not always, and not by construction: see
    :func:`_quadrature_converged` for where it understates and by how much.

    Refinement still cannot see a grid too coarse to resolve the profile
    *itself*, where both resolutions are equally blind and agree on nothing.
    That is a property of ``integration_limit`` and ``n_quad`` alone -- the
    spacing is ``2 * integration_limit * sigma / (n_quad - 1)`` and the profile's
    scale is ``sigma``, so ``sigma`` cancels -- so it is checked directly. It is
    not a formality: of 39,054 sampled geometries this gate blocks, refinement
    alone would have certified 1,546, every one of them as exactly zero.
    """
    track_offset = clock_array.track_offset
    intervals = n_quad - 1
    # Points per sigma, independent of sigma. Below this the profile is not
    # resolved at either resolution, so refinement would compare two equally
    # blind answers and certify them.
    resolves_profile = (n_quad - 1) >= 2.0 * integration_limit * _MIN_POINTS_PER_SIGMA

    shape = (params_batch.shape[0], len(clock_array.positions))
    potential = np.full(shape, np.nan)
    converged = np.zeros(shape, dtype=bool)
    if not resolves_profile:
        return potential, converged

    with np.errstate(over="ignore", invalid="ignore"):
        for index, clock_position in enumerate(clock_array.positions[:, 0]):
            # Displacement from the profile centre, never an absolute coordinate.
            clock_offset = clock_position - params_batch[:, 0]
            peak = _closed_form_peak(
                params_batch, clock_offset, track_offset, integration_limit
            )
            coarse_smooth, fine_smooth = _smooth_integral_pair(
                params_batch, clock_offset, track_offset, integration_limit, intervals
            )
            # Halving the step quarters a second-order error, so this cancels
            # it. Both values come from the same ordinates, so the accuracy is
            # free -- but the error is only second order where the integrand is
            # smooth enough. The transition of width ``track_offset`` around the
            # clock, which the grid steps over when it is narrow, contributes a
            # FIRST-order term that this does not cancel, so extrapolating can
            # be worse than the finer grid alone. Measured at 1.09%, 0.68% and
            # 3.78% of certified samples across three searches, worst factor 95,
            # 329 and 126: the rate is sampling-dependent, the phenomenon is
            # not. It is kept because the median case is orders better and the
            # tolerance was measured to hold regardless.
            extrapolated = (4.0 * fine_smooth - coarse_smooth) / 3.0
            amplitude = params_batch[:, 2]
            coarse = -amplitude * (coarse_smooth + peak)
            fine = -amplitude * (extrapolated + peak)
            certified = _quadrature_converged(coarse, fine)
            potential[:, index] = np.where(certified, fine, np.nan)
            converged[:, index] = certified
    return potential, converged


def _density_integration_bounds(
    mu: NDArray[np.float64] | np.float64,
    sigma: NDArray[np.float64] | np.float64,
    integration_limit: float,
    clock_array: ClockArray,
) -> tuple[NDArray[np.float64] | np.float64, NDArray[np.float64] | np.float64]:
    with np.errstate(over="ignore", invalid="ignore", under="ignore"):
        half_width = integration_limit * sigma
        lo = mu - half_width
        hi = mu + half_width
        span = np.asarray(hi) - np.asarray(lo)
        endpoints = np.stack((np.asarray(lo), np.asarray(hi)), axis=-1)
        offsets = endpoints[..., np.newaxis] - clock_array.positions[:, 0]
        distance_squared = offsets**2 + np.square(np.float64(clock_array.track_offset))
    if (
        not np.all(np.isfinite(lo))
        or not np.all(np.isfinite(hi))
        or not np.all(np.isfinite(span))
        or not np.all(span > 0.0)
        or not np.all(np.isfinite(distance_squared))
    ):
        raise PhysicsDomainError(
            "density integration bounds and geometry must be finite"
        )
    return lo, hi


def _fraction_frexp(value: Fraction) -> tuple[float, int]:
    """Return ``(mantissa, exponent)`` with ``value ≈ mantissa * 2**exponent``.

    ``value`` must be strictly positive. ``mantissa`` lies in ``[0.5, 1.0)``
    and is rounded directly from the bit-shifted rational, avoiding any
    intermediate overflow or subnormal precision loss.
    """
    shift = value.numerator.bit_length() - value.denominator.bit_length()
    if shift >= 0:
        mantissa = value.numerator / (value.denominator << shift)
    else:
        mantissa = (value.numerator << (-shift)) / value.denominator
    while mantissa >= 1.0:
        mantissa *= 0.5
        shift += 1
    return mantissa, shift


def _fraction_ldexp_float(value: Fraction, exp_shift: int) -> float:
    """Return ``float(value * 2**exp_shift)`` without intermediate overflow.

    Normal results are correctly rounded from the float mantissa; a subnormal
    result can be rounded twice and so differ by one subnormal step (possibly
    to zero) from direct rational conversion.
    """
    if value == 0:
        return 0.0
    sign = -1.0 if value < 0 else 1.0
    mantissa, exp = _fraction_frexp(abs(value))
    total_exp = exp + exp_shift
    if total_exp < -1075:
        return 0.0
    return sign * math.ldexp(mantissa, total_exp)


def _fraction_log(value: Fraction) -> float:
    """Return ``log(value)`` for any positive exact rational without overflow.

    The rational is first rounded to a float mantissa (so values within
    ``2**-53`` of one can return 0), and ``exp * log(2)`` adds an error that
    grows with the binary exponent: about ``7e-14`` absolute at ``2**-1000``.
    Callers use the result only where that absolute error is negligible.
    """
    mantissa, exp = _fraction_frexp(value)
    if mantissa < math.sqrt(0.5):
        mantissa *= 2.0
        exp -= 1
    if exp == 0:
        return math.log(mantissa)
    return math.log(mantissa) + exp * math.log(2.0)


def _fraction_asinh(value: Fraction) -> float:
    """Return ``arcsinh(value)`` accurately for any nonnegative exact rational."""
    if value == 0:
        return 0.0
    mantissa, exp = _fraction_frexp(value)
    if exp > 30:
        return math.log(2.0 * mantissa) + exp * math.log(2.0)
    if exp < -1021:
        return math.ldexp(mantissa, exp)
    return math.asinh(math.ldexp(mantissa, exp))


def _scalar_quad(
    func: Callable[[float], float],
    lower: float,
    upper: float,
    points: list[float],
) -> tuple[float, float]:
    """Run SciPy adaptive Gauss-Kronrod and reject non-convergent outputs."""
    from scipy.integrate import quad

    if lower >= upper:
        return 0.0, 0.0
    valid_points = sorted({point for point in points if lower < point < upper})
    options: dict[str, object] = {
        "epsabs": 0.0,
        "epsrel": _SCALAR_QUAD_EPSREL,
        "limit": _SCALAR_QUAD_LIMIT,
        "full_output": 1,
    }
    if valid_points:
        options["points"] = valid_points
    quadrature = quad(func, lower, upper, **options)
    if len(quadrature) != 3:
        raise PhysicsDomainError("density quadrature failed")
    value, error, _ = quadrature
    if (
        not (math.isfinite(value) and math.isfinite(error))
        or value < 0.0
        or error < 0.0
    ):
        raise PhysicsDomainError("density quadrature failed")
    return float(value), float(error)


def _scalar_one_sided_sinh_integral(
    clock_z_q: Fraction,
    sigma_q: Fraction,
    s1_q: Fraction,
    s2_q: Fraction,
    h_q: Fraction,
    z_lo_q: Fraction,
    z_hi_q: Fraction,
) -> tuple[float, float]:
    """Integrate ``exp(-0.5 * z^2) / sqrt((t - d)^2 + h^2)`` via ``sinh`` substitution.

    Handles a one-sided piece where physical distance ``t - d`` runs from exact
    ``s1_q >= 0`` to ``s2_q`` and ``z = clock_z_q + (t - d) / sigma_q``.
    Substituting ``t - d = h * sinh(u)`` removes the kernel peak analytically;
    for ``u > 20`` we switch to ``w = u - u_hi <= 0`` so ``sinh(u)`` never
    overflows. Exact rationals keep endpoint distances and breakpoints free of
    float64 cancellation and subnormal corruption.
    """
    if s2_q <= s1_q:
        return 0.0, 0.0
    u1 = _fraction_asinh(s1_q / h_q)
    u2 = _fraction_asinh(s2_q / h_q)
    clock_z = float(clock_z_q)
    s1_z_q = s1_q / sigma_q
    s2_z_q = s2_q / sigma_q
    total_value = 0.0
    total_error = 0.0

    u_mid = min(u2, _SCALAR_SINH_ASYMPTOTIC_U)
    if u1 < u_mid:
        eta = float(h_q / sigma_q)

        def integrand_small(u: float) -> float:
            z = clock_z + eta * math.sinh(u)
            return math.exp(-0.5 * z * z)

        points: list[float] = []
        for z_mark in _SCALAR_GAUSS_MARKS:
            z_mark_q = Fraction(z_mark)
            dz_q = z_mark_q - clock_z_q
            if z_lo_q < z_mark_q < z_hi_q and s1_z_q < dz_q < s2_z_q:
                u_mark = _fraction_asinh((dz_q * sigma_q) / h_q)
                if u1 < u_mark < u_mid:
                    points.append(u_mark)
        value, error = _scalar_quad(integrand_small, u1, u_mid, points)
        total_value += value
        total_error += error

    if u2 > _SCALAR_SINH_ASYMPTOTIC_U:
        if u1 > _SCALAR_SINH_ASYMPTOTIC_U:
            w_lo = _fraction_log(s1_q / s2_q)
        else:
            w_lo = _SCALAR_SINH_ASYMPTOTIC_U - u2

        if w_lo < _SCALAR_FLAT_LOG_CUTOFF:
            total_value += (_SCALAR_FLAT_LOG_CUTOFF - w_lo) * math.exp(
                -0.5 * clock_z * clock_z
            )
            w_start = _SCALAR_FLAT_LOG_CUTOFF
        else:
            w_start = w_lo

        if w_start < 0.0:
            s2_z = float(s2_z_q)

            def integrand_large(w: float) -> float:
                z = clock_z + s2_z * math.exp(w)
                return math.exp(-0.5 * z * z)

            points_w: list[float] = []
            for z_mark in _SCALAR_GAUSS_MARKS:
                z_mark_q = Fraction(z_mark)
                dz_q = z_mark_q - clock_z_q
                if dz_q > 0 and s1_z_q < dz_q < s2_z_q:
                    w_mark = _fraction_log(dz_q / s2_z_q)
                    if w_start < w_mark < 0.0:
                        points_w.append(w_mark)
            value, error = _scalar_quad(integrand_large, w_start, 0.0, points_w)
            total_value += value
            total_error += error

    return total_value, total_error


def _scalar_density_potential(
    mu: float,
    sigma: float,
    amplitude: float,
    clock_position: float,
    track_offset: float,
    limit: float,
) -> tuple[float, float]:
    """Integrate one clock's Gaussian-density potential and its uncertainty.

    Uses adaptive Gauss-Kronrod quadrature independent of
    :func:`_density_potential_batch`. Integrating over
    ``[-min(limit, 25) * sigma, +min(limit, 25) * sigma]`` with exact rational
    endpoint geometry preserves translation and scale invariance, prevents wide
    limits from missing the Gaussian core, and avoids float64 rounding or
    subnormal corruption at truncation edges and tiny widths. When the minimum
    clock-to-interval distance is at least the clipped half-width, the kernel
    varies by at most a factor of three across the span and is integrated
    directly; otherwise a ``sinh`` substitution removes the kernel peak
    analytically.
    """
    if amplitude == 0.0:
        return 0.0, 0.0
    l_eff = min(limit, _SCALAR_GAUSS_CUTOFF)
    l_q = Fraction(l_eff)
    sigma_q = Fraction(sigma)
    h_q = Fraction(track_offset)
    half_width_q = l_q * sigma_q
    clock_offset_q = Fraction(clock_position) - Fraction(mu)
    gap_q = max(Fraction(0), abs(clock_offset_q) - half_width_q)

    if gap_q * gap_q + h_q * h_q >= half_width_q * half_width_q:
        _, scale_exp = _fraction_frexp(max(gap_q, h_q))
        gap_s = _fraction_ldexp_float(gap_q, -scale_exp)
        h_s = _fraction_ldexp_float(h_q, -scale_exp)
        r_min_s = math.hypot(gap_s, h_s)
        half_width_over_r = _fraction_ldexp_float(half_width_q, -scale_exp) / r_min_s
        offset_over_r = _fraction_ldexp_float(clock_offset_q, -scale_exp) / r_min_s
        track_over_r = h_s / r_min_s

        def integrand_smooth(s: float) -> float:
            z = l_eff * s
            return math.exp(-0.5 * z * z) / math.hypot(
                half_width_over_r * s - offset_over_r, track_over_r
            )

        points = [
            z_mark / l_eff for z_mark in _SCALAR_GAUSS_MARKS if abs(z_mark) < l_eff
        ]
        value, error = _scalar_quad(integrand_smooth, -1.0, 1.0, points)
        if value <= 0.0 or error > _SCALAR_QUAD_MAX_RTOL * value:
            raise PhysicsDomainError(
                "density quadrature failed: error estimate exceeds tolerance"
            )

        m_a, e_a = math.frexp(amplitude)
        m_hw, e_hw = _fraction_frexp(half_width_q)
        m_r, e_r = math.frexp(r_min_s)
        m_v, e_v = math.frexp(value)
        scale_mant = (m_a * m_hw) / m_r
        scale_exp_tot = e_a + e_hw - (e_r + scale_exp)
        try:
            magnitude = math.ldexp(scale_mant * m_v, scale_exp_tot + e_v)
        except OverflowError as exc:
            raise PhysicsDomainError(
                "density quadrature failed: potential is not finite"
            ) from exc
        if not math.isfinite(magnitude):
            raise PhysicsDomainError(
                "density quadrature failed: potential is not finite"
            )
        if error > 0.0:
            m_e, e_e = math.frexp(error)
            quad_error = math.ldexp(scale_mant * m_e, scale_exp_tot + e_e)
        else:
            quad_error = 0.0
        uncertainty = quad_error + _SCALAR_ROUNDING_RTOL * magnitude
        return (-magnitude if magnitude > 0.0 else 0.0), uncertainty

    clock_z_q = clock_offset_q / sigma_q
    d_lo_q = -half_width_q - clock_offset_q
    d_hi_q = half_width_q - clock_offset_q
    if d_lo_q >= 0:
        value, error = _scalar_one_sided_sinh_integral(
            clock_z_q,
            sigma_q,
            d_lo_q,
            d_hi_q,
            h_q,
            -l_q,
            l_q,
        )
    elif d_hi_q <= 0:
        value, error = _scalar_one_sided_sinh_integral(
            -clock_z_q,
            sigma_q,
            -d_hi_q,
            -d_lo_q,
            h_q,
            -l_q,
            l_q,
        )
    else:
        left_val, left_err = _scalar_one_sided_sinh_integral(
            -clock_z_q,
            sigma_q,
            Fraction(0),
            -d_lo_q,
            h_q,
            -clock_z_q,
            l_q,
        )
        right_val, right_err = _scalar_one_sided_sinh_integral(
            clock_z_q,
            sigma_q,
            Fraction(0),
            d_hi_q,
            h_q,
            clock_z_q,
            l_q,
        )
        value = left_val + right_val
        error = left_err + right_err

    if value <= 0.0 or error > _SCALAR_QUAD_MAX_RTOL * value:
        raise PhysicsDomainError(
            "density quadrature failed: error estimate exceeds tolerance"
        )
    magnitude = amplitude * value
    if not math.isfinite(magnitude):
        raise PhysicsDomainError("density quadrature failed: potential is not finite")
    quad_error = amplitude * error
    uncertainty = quad_error + _SCALAR_ROUNDING_RTOL * magnitude
    return (-magnitude if magnitude > 0.0 else 0.0), uncertainty


def clock_rates_density_gaussian(
    params: NDArray[np.floating],
    clock_array: ClockArray,
    integration_limit: float = 10.0,
) -> NDArray[np.float64]:
    """Evaluate a one-dimensional Gaussian line-density profile."""
    values = _validate_density_params(params, batch=False)
    limit = _validate_density_context(clock_array, integration_limit)
    mu, sigma, amplitude = values
    _density_integration_bounds(mu, sigma, limit, clock_array)
    potential = np.empty(len(clock_array.positions))
    uncertainty = np.empty(len(clock_array.positions))

    for index, clock_position in enumerate(clock_array.positions[:, 0]):
        potential[index], uncertainty[index] = _scalar_density_potential(
            float(mu),
            float(sigma),
            float(amplitude),
            float(clock_position),
            float(clock_array.track_offset),
            limit,
        )
    _validate_potential(potential)
    for pot, unc in zip(potential, uncertainty, strict=True):
        # Compare the uncertainty with the remaining gap rather than adding it to
        # |Phi|: the sum can round down onto the cutoff and hide an overlap. The
        # subtraction is exact (Sterbenz) whenever |Phi| lies within a factor of
        # two of the cutoff, which is the only place an overlap can occur.
        if float(unc) > _MAX_ABS_POTENTIAL - abs(float(pot)):
            raise PhysicsDomainError(
                "density quadrature uncertainty overlaps the weak-field boundary"
            )
    return time_dilation_factor(potential)


def clock_rates_density_gaussian_batch(
    params_batch: NDArray[np.floating],
    clock_array: ClockArray,
    integration_limit: float = 10.0,
    n_quad: int = 200,
) -> NDArray[np.float64]:
    """Evaluate Gaussian density candidates using vectorized quadrature."""
    values = _validate_density_params(params_batch, batch=True)
    limit = _validate_density_context(clock_array, integration_limit)
    if isinstance(n_quad, (bool, np.bool_)) or not isinstance(n_quad, Integral):
        raise ValueError("n_quad must be an integer >= 2")
    count = int(n_quad)
    if count < 2:
        raise ValueError("n_quad must be an integer >= 2")
    _density_integration_bounds(values[:, 0], values[:, 1], limit, clock_array)
    potential, converged = _density_potential_batch(values, clock_array, limit, count)
    if not np.all(converged):
        raise PhysicsDomainError(
            "density quadrature did not converge; refine n_quad or widen "
            "track_offset relative to sigma"
        )
    if not np.all(np.isfinite(potential)):
        raise PhysicsDomainError("computed density potential must be finite")
    rates = time_dilation_factor(potential.reshape(-1))
    return rates.reshape(potential.shape)
