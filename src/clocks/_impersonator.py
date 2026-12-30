"""A three-mass world that the five clocks cannot tell from the two-mass truth.

The truth has two masses. With five clocks, three masses leave five equations
(one per clock) in six unknowns (three positions, three masses); fixing the
lightest mass leaves five unknowns for five readings, so there is room for a
world that matches the truth's noise-free clock rates. This module finds one by
Newton's method and refuses it unless it is ordered, inside the prior box,
inside the weak field, an exact match at the five clocks, a regular solution of
the five equations, and no lighter anywhere than the mass it fixed. No inference
is run: the world is solved, not sampled.

The solve works on potentials, Phi_i = -sum_j M_j / r_ij with
r_ij = sqrt((c_i - x_j)^2 + offset^2). Matching potentials matches rates, since
a rate is sqrt(1 + 2 Phi), and it keeps the library's weak-field refusal out of
the iteration. ``check_world`` then measures the result with ``clock_rates``,
so the library's forward model, not the solver's formula, judges it.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import ROUND_FLOOR, Decimal

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from numpy.typing import NDArray

from clocks._demos.demo_model_comparison import scenario
from clocks._figures import _band_style
from clocks._style import Palette
from clocks.physics import PhysicsDomainError, clock_rates
from clocks.types import ClockArray, MassConfig

LIGHT_MASS = 0.01
SIXTH_CLOCK = -2.25
# Start for x0, x1, x2, M1, M2; M0 is fixed at the light mass.
GUESS = (-2.7, -1.8, 3.0, 0.035, 0.03)
MAX_NEWTON_STEPS = 50
RESIDUAL_TOLERANCE = 1e-12
DISPLAY_DECIMALS = 4
IMPERSONATOR_SIZE = (7.5, 4.2)

_SOLVED_COLUMNS = [0, 1, 2, 4, 5]  # all but M0 among (x0, x1, x2, M0, M1, M2)
_STEP_TOLERANCE = 1e-14
_SUPERSCRIPTS = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


@dataclass(frozen=True, eq=False)
class Setup:
    """The truth, the five clocks, a sixth clock, and the noise they carry."""

    truth: MassConfig
    clock_array: ClockArray
    sixth: float
    light_mass: float
    prior_ranges: tuple[tuple[float, float], tuple[float, float]]
    noise_std: float
    n_observations: int

    @property
    def standard_error(self) -> float:
        return self.noise_std / float(np.sqrt(self.n_observations))

    def six_clocks(self) -> ClockArray:
        """The five clocks, then the sixth, at the same track offset."""
        positions = np.vstack([self.clock_array.positions, [[self.sixth]]])
        return ClockArray(positions, track_offset=self.clock_array.track_offset)


@dataclass(frozen=True, eq=False)
class Impersonator:
    """The solved world and its signed gaps, in standard errors, at six clocks."""

    setup: Setup
    world: MassConfig
    gaps: NDArray[np.float64]


def demo_setup() -> Setup:
    """The model-comparison demo's scenario, with the sixth clock and light mass."""
    packaged = scenario()
    truth = MassConfig(packaged.true_params[:2].reshape(2, 1), packaged.true_params[2:])
    return Setup(
        truth=truth,
        clock_array=packaged.clock_array,
        sixth=SIXTH_CLOCK,
        light_mass=LIGHT_MASS,
        prior_ranges=(packaged.prior_ranges[0], packaged.prior_ranges[1]),
        noise_std=packaged.noise_std,
        n_observations=packaged.n_observations,
    )


def impersonate(setup: Setup) -> Impersonator:
    """Solve, check and measure the world that impersonates the truth."""
    world = solve(setup)
    check_world(setup, world)
    if setup.light_mass > float(np.min(world.masses)):
        raise ValueError(
            f"the fixed mass {setup.light_mass:g} is not the lightest: "
            f"masses {tuple(float(m) for m in world.masses)}"
        )
    return Impersonator(setup=setup, world=world, gaps=rate_gaps(setup, world))


def solve(setup: Setup, guess: Sequence[float] = GUESS) -> MassConfig:
    """Newton's method on the five potential equations, from ``guess``."""
    if setup.clock_array.positions.shape[0] != 5:
        raise ValueError(
            "the solve needs exactly five clocks, got "
            f"{setup.clock_array.positions.shape[0]}"
        )
    u = _newton(setup, guess)
    if u is None:
        raise ValueError(f"the solve did not converge from {tuple(guess)}")
    return MassConfig(
        positions=u[:3].reshape(3, 1),
        masses=np.array([setup.light_mass, u[3], u[4]]),
    )


def check_world(setup: Setup, world: MassConfig) -> None:
    """Raise ValueError at the first failing guard; return None if all pass."""
    xs = world.positions[:, 0]
    if len(xs) != 3:
        raise ValueError(f"the world does not have exactly three masses: {len(xs)}")
    if not np.all(np.diff(xs) > 0):
        raise ValueError(
            f"the world's positions are not ordered: {tuple(float(x) for x in xs)}"
        )
    (x_low, x_high), (m_low, m_high) = setup.prior_ranges
    if (
        np.any(xs < x_low)
        or np.any(xs > x_high)
        or np.any(world.masses < m_low)
        or np.any(world.masses > m_high)
    ):
        raise ValueError(
            f"the world is outside the prior box {setup.prior_ranges}: "
            f"positions {tuple(float(x) for x in xs)}, "
            f"masses {tuple(float(m) for m in world.masses)}"
        )
    six = setup.six_clocks()
    try:
        truth_rates = clock_rates(setup.truth, six)
    except PhysicsDomainError as error:
        raise ValueError(f"the truth leaves the weak field: {error}") from error
    try:
        world_rates = clock_rates(world, six)
    except PhysicsDomainError as error:
        raise ValueError(
            f"the three-mass world leaves the weak field: {error}"
        ) from error
    residual = float(np.max(np.abs(world_rates[:5] - truth_rates[:5])))
    if not residual < RESIDUAL_TOLERANCE:
        raise ValueError(
            f"rate residual {residual:.3e} is not below {RESIDUAL_TOLERANCE:g}"
        )
    rank = int(np.linalg.matrix_rank(_jacobian(xs, world.masses, setup)))
    if rank != 5:
        raise ValueError(f"Jacobian has rank {rank}, not 5")


def rate_gaps(setup: Setup, world: MassConfig) -> NDArray[np.float64]:
    """Signed (world - truth) rate gaps at the six clocks, in standard errors."""
    six = setup.six_clocks()
    return (clock_rates(world, six) - clock_rates(setup.truth, six)) / (
        setup.standard_error
    )


def impersonator_figure(imp: Impersonator, colors: Palette) -> Figure:
    """Draw both worlds' masses, and the signed rate gaps at the six clocks."""
    fig, (left, right) = plt.subplots(1, 2, figsize=IMPERSONATOR_SIZE)
    _draw_worlds(left, imp, colors)
    _draw_gaps(right, imp, colors)
    return fig


def counting_sentence(imp: Impersonator) -> str:
    return (
        "A three-mass world has six numbers to choose, a position and a mass for "
        "each, and the five clocks give five readings to match, so there is room "
        "for a whole family of three-mass worlds whose noise-free readings all "
        "match the truth’s. The figure shows one member, found by fixing the "
        f"lightest mass at {imp.setup.light_mass:g} and solving for the other five "
        "numbers."
    )


def world_sentence(imp: Impersonator) -> str:
    world, truth = imp.world, imp.setup.truth
    m = [_shown(v) for v in world.masses]
    x = [_shown(v) for v in world.positions[:, 0]]
    t_m = [f"{v:g}" for v in truth.masses]
    t_x = [f"{v:g}" for v in truth.positions[:, 0]]
    return (
        f"The world in the figure has masses {m[0]}, {m[1]} and {m[2]} at "
        f"x = {x[0]}, {x[1]} and {x[2]}, where the truth has {t_m[0]} at "
        f"x = {t_x[0]} and {t_m[1]} at x = {t_x[1]}; its masses add up to "
        f"{_shown(float(np.sum(world.masses)))}, against the truth’s "
        f"{float(np.sum(truth.masses)):g}."
    )


def match_sentence(imp: Impersonator) -> str:
    setup = imp.setup
    standard_error = setup.standard_error
    solved = max(
        float(np.max(np.abs(imp.gaps[:5]))), float(np.spacing(1.0)) / standard_error
    )
    exponent = math.floor(math.log10(solved)) + 1
    power = f"10{str(exponent).translate(_SUPERSCRIPTS)}"
    printed = MassConfig(
        np.array([float(_shown(v)) for v in imp.world.positions[:, 0]]).reshape(-1, 1),
        np.array([float(_shown(v)) for v in imp.world.masses]),
    )
    five = setup.clock_array
    printed_gap = float(
        np.max(
            np.abs(clock_rates(printed, five) - clock_rates(setup.truth, five))
            / standard_error
        )
    )
    return (
        "As solved, before rounding, its noise-free rates at the five clocks "
        f"differ from the truth’s by less than {power} standard errors of the "
        f"average of {setup.n_observations} readings; with the values rounded as "
        f"printed here, by less than {_next_hundredth(printed_gap):.2f}."
    )


def separation_sentence(imp: Impersonator) -> str:
    gap = float(imp.gaps[5])
    size = f"{abs(gap):.1f}"
    if float(size) == 0.0:
        raise ValueError(
            f"the sixth-clock gap {gap:g} standard errors is too small to print "
            "with a direction"
        )
    direction = "faster" if gap > 0 else "slower"
    return (
        f"At a sixth clock at x = {imp.setup.sixth:g}, on the same line, the "
        f"three-mass world’s clock would tick {direction} than the truth’s by "
        f"{size} standard errors of the same average."
    )


def _draw_worlds(ax: Axes, imp: Impersonator, colors: Palette) -> None:
    setup = imp.setup
    clock_x = setup.clock_array.positions[:, 0]
    ax.plot(
        clock_x,
        np.zeros_like(clock_x),
        color=colors.ink,
        marker="s",
        markersize=6,
        linestyle="none",
        clip_on=False,
        zorder=2.75,  # above the spines (2.5), below the truth masses (3)
        gid="clocks",
    )
    ax.plot(
        [setup.sixth],
        [0.0],
        color=colors.ink,
        marker="s",
        markersize=6,
        markerfacecolor=colors.background,  # opaque, so the spine stays behind
        markeredgecolor=colors.ink,
        markeredgewidth=1.0,
        linestyle="none",
        clip_on=False,
        zorder=2.75,
        gid="sixth-clock",
    )
    truth_x = setup.truth.positions[:, 0]
    world_x = imp.world.positions[:, 0]
    # A wider truth stem under the dashed one keeps both visible where they meet.
    ax.vlines(
        truth_x,
        0,
        setup.truth.masses,
        colors=colors.truth,
        linewidth=1.6 * plt.rcParams["lines.linewidth"],
        zorder=1.9,
        gid="truth-stems",
    )
    ax.plot(
        truth_x,
        setup.truth.masses,
        color=colors.truth,
        marker="o",
        markersize=5,
        linestyle="none",
        zorder=3,
        label="truth",
        gid="truth-masses",
    )
    ax.vlines(
        world_x,
        0,
        imp.world.masses,
        colors=colors.belief_alt,
        linestyles="dashed",
        zorder=2,
        gid="impersonator-stems",
    )
    ax.plot(
        world_x,
        imp.world.masses,
        color=colors.belief_alt,
        marker="D",
        markersize=9,
        markerfacecolor="none",
        markeredgewidth=1.5,
        linestyle="none",
        zorder=4,
        label="impersonator",
        gid="impersonator-masses",
    )
    ax.set_xlim(*setup.prior_ranges[0])
    ax.set_ylim(0, 1.15 * max(setup.truth.masses.max(), imp.world.masses.max()))
    ax.set_xlabel("position along the track")
    ax.set_ylabel("mass")
    ax.legend(loc="upper right")


def _draw_gaps(ax: Axes, imp: Impersonator, colors: Palette) -> None:
    setup = imp.setup
    x_low, x_high = setup.prior_ranges[0]
    clock_x = setup.clock_array.positions[:, 0]
    ax.fill_between([x_low, x_high], -1, 1, zorder=0, gid="band", **_band_style(colors))
    ax.axhline(0, color=colors.threshold, linestyle="dashed", gid="zero")
    ax.plot(
        clock_x,
        imp.gaps[:5],
        color=colors.ink,
        marker="s",
        markersize=6,
        linestyle="none",
        zorder=3,
        gid="gaps",
    )
    ax.plot(
        [setup.sixth],
        [imp.gaps[5]],
        color=colors.ink,
        marker="s",
        markersize=6,
        markerfacecolor="none",
        linestyle="none",
        zorder=3,
        gid="gap-sixth",
    )
    reach = max(1.5, 1.15 * float(np.max(np.abs(imp.gaps))))
    ax.set_xlim(x_low, x_high)
    ax.set_ylim(-reach, reach)
    ax.set_xlabel("position along the track")
    ax.set_ylabel("rate difference (standard errors)")


def _shown(value: float) -> str:
    return f"{float(value):.{DISPLAY_DECIMALS}f}"


def _next_hundredth(value: float) -> float:
    """The hundredth strictly above ``value``, exact in decimal."""
    floored = Decimal(repr(float(value))).quantize(
        Decimal("0.01"), rounding=ROUND_FLOOR
    )
    return float(floored + Decimal("0.01"))


def _newton(setup: Setup, guess: Sequence[float]) -> NDArray[np.float64] | None:
    """Unknowns (x0, x1, x2, M1, M2), M0 fixed; None unless it converges."""
    target = _potentials(
        setup.truth.positions[:, 0], setup.truth.masses, setup.clock_array
    )
    u = np.array(guess, dtype=np.float64)
    with np.errstate(all="ignore"):  # a diverging start is reported, not warned
        for _ in range(MAX_NEWTON_STEPS):
            xs, ms = u[:3], np.array([setup.light_mass, u[3], u[4]])
            f = _potentials(xs, ms, setup.clock_array) - target
            jacobian = _jacobian(xs, ms, setup)[:, _SOLVED_COLUMNS]
            try:
                step = np.linalg.solve(jacobian, f)
            except np.linalg.LinAlgError:
                return None
            u = u - step
            if not np.all(np.isfinite(u)):
                return None
            if np.max(np.abs(step)) <= _STEP_TOLERANCE * max(1.0, np.max(np.abs(u))):
                return u
    return None


def _distances(
    xs: NDArray[np.float64], clock_array: ClockArray
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Signed offsets (c_i - x_j) along the line, and distances r_ij."""
    along = clock_array.positions[:, 0][:, None] - xs[None, :]
    return along, np.sqrt(along**2 + clock_array.track_offset**2)


def _potentials(
    xs: NDArray[np.float64], ms: NDArray[np.float64], clock_array: ClockArray
) -> NDArray[np.float64]:
    _, r = _distances(xs, clock_array)
    return -np.sum(ms[None, :] / r, axis=1)


def _jacobian(
    xs: NDArray[np.float64], ms: NDArray[np.float64], setup: Setup
) -> NDArray[np.float64]:
    """d Phi_i / d (x0, x1, x2, M0, M1, M2) at the five clocks."""
    along, r = _distances(xs, setup.clock_array)
    d_positions = -ms[None, :] * along / r**3
    d_masses = -1.0 / r
    return np.hstack([d_positions, d_masses])
