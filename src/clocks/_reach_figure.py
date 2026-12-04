"""Direction and distance errors in the population study, and their summaries."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import TYPE_CHECKING, NamedTuple, cast

import numpy as np
from numpy.typing import NDArray

from clocks._population_study import PopulationStudy, stratum_summary
from clocks._reliability import RELIABILITY_RANGE_STRATUM_EDGES
from clocks._scenarios import ECHO_R_HEAD, build_head_lattice

if TYPE_CHECKING:
    from matplotlib.figure import Figure

    from clocks._style import Palette

REACH_SIZE = (7.5, 5.4)


class CaseErrors(NamedTuple):
    """The ranges, two errors, and band indices in study case order."""

    range_r: NDArray[np.float64]
    direction_deg: NDArray[np.float64]
    distance_error: NDArray[np.float64]
    stratum: NDArray[np.int64]


class BandErrors(NamedTuple):
    """A band's edges, counts, and (q25, median, q75) for each error."""

    lower: float
    upper: float
    n: int
    successes: int
    direction: tuple[float, float, float]
    distance: tuple[float, float, float]


class _ZeroPosition(ValueError):
    def __init__(self, row: int) -> None:
        self.row = row
        super().__init__(f"zero position norm at row {row}")


def angle_and_distance_error(
    truth: NDArray, estimate: NDArray
) -> tuple[NDArray, NDArray]:
    """Return the angle in degrees and the relative radial error for each row."""
    truth = np.asarray(truth, dtype=np.float64)
    estimate = np.asarray(estimate, dtype=np.float64)
    true_norm = np.linalg.norm(truth, axis=1)
    estimate_norm = np.linalg.norm(estimate, axis=1)
    zero_rows = np.flatnonzero((true_norm == 0.0) | (estimate_norm == 0.0))
    if zero_rows.size:
        raise _ZeroPosition(int(zero_rows[0]))

    cross_norm = np.linalg.norm(np.cross(truth, estimate), axis=1)
    dot = np.sum(truth * estimate, axis=1)
    direction = np.degrees(np.arctan2(cross_norm, dot))
    distance = np.abs(estimate_norm - true_norm) / true_norm
    return direction, distance


def case_errors(study: PopulationStudy) -> CaseErrors:
    """Calculate both errors from the matched truth and estimated positions."""
    truth = np.array([case.truth_position for case in study.cases])
    estimate = np.array([case.mean[:3] for case in study.cases])
    try:
        direction, distance = angle_and_distance_error(truth, estimate)
    except _ZeroPosition as error:
        raise ValueError(
            f"zero position norm for case {study.cases[error.row].case_id}"
        ) from error
    return CaseErrors(
        range_r=np.array([case.range_r for case in study.cases], dtype=np.float64),
        direction_deg=direction,
        distance_error=distance,
        stratum=np.array([case.stratum_index for case in study.cases], dtype=np.int64),
    )


def _quartiles(values: NDArray[np.float64]) -> tuple[float, float, float]:
    lower, median, upper = np.percentile(values, [25, 50, 75])
    return float(lower), float(median), float(upper)


def _band_errors(study: PopulationStudy, errors: CaseErrors) -> tuple[BandErrors, ...]:
    bands = []
    for i, summary in enumerate(stratum_summary(study)):
        members = errors.stratum == i
        bands.append(
            BandErrors(
                lower=summary.lower,
                upper=summary.upper,
                n=summary.n,
                successes=summary.successes,
                direction=_quartiles(errors.direction_deg[members]),
                distance=_quartiles(errors.distance_error[members]),
            )
        )
    return tuple(bands)


def band_errors(study: PopulationStudy) -> tuple[BandErrors, ...]:
    """Summarize the middle half and median of both errors, nearest band first."""
    return _band_errors(study, case_errors(study))


def reach_figure(study: PopulationStudy, colors: Palette) -> Figure:
    """Draw the errors for every case, with band medians and middle halves."""
    import matplotlib.pyplot as plt
    from matplotlib.ticker import NullLocator

    errors = case_errors(study)
    bands = _band_errors(study, errors)
    edges = RELIABILITY_RANGE_STRATUM_EDGES
    fig, (direction, distance) = plt.subplots(2, 1, figsize=REACH_SIZE, sharex=True)
    for ax, name, values, quartiles in (
        (direction, "direction", errors.direction_deg, [b.direction for b in bands]),
        (distance, "distance", errors.distance_error, [b.distance for b in bands]),
    ):
        ax.grid(visible=False, axis="x")
        for edge in edges:
            ax.axvline(edge, color=colors.grid, linewidth=0.8, zorder=0)
        ax.scatter(
            errors.range_r,
            values,
            color=colors.belief,
            s=10,
            alpha=0.5,
            linewidths=0,
            gid=f"{name}-cases",
        )
        for i, (band, (q25, median, q75)) in enumerate(
            zip(bands, quartiles, strict=True)
        ):
            middle = math.sqrt(band.lower * band.upper)
            ax.vlines(
                middle,
                q25,
                q75,
                color=colors.ink,
                linewidth=1.5,
                zorder=3,
                gid=f"{name}-iqr-{i}",
            )
            ax.plot(
                [middle],
                [median],
                linestyle="none",
                marker="o",
                markersize=5,
                color=colors.ink,
                zorder=4,
                gid=f"{name}-median-{i}",
            )
        peak = float(values.max()) or 1.0
        ax.set_ylim(-0.02 * peak, 1.08 * peak)

    distance.set_xscale("log")
    distance.set_xlim(edges[0], edges[-1])
    distance.xaxis.set_minor_locator(NullLocator())
    distance.set_xticks(list(edges), [f"{edge:.2f}" for edge in edges])
    distance.set_xlabel("range (head circumradii)")
    direction.set_ylabel("direction error (degrees)")
    distance.set_ylabel("distance error (fraction of true distance)")
    return fig


def _acceptance_limits(study: PopulationStudy) -> tuple[float, float]:
    acceptance = cast(Mapping[str, object], study.header["acceptance"])
    return (
        cast(float, acceptance["position_error_max"]),
        cast(float, acceptance["mass_error_max"]),
    )


def clock_spacing() -> float:
    """The distance between neighbouring clocks of the head lattice."""
    positions = build_head_lattice().positions
    apart = np.linalg.norm(positions[:, None, :] - positions[None, :, :], axis=2)
    return float(apart[apart > 0].min())


def band_passes_sentence(study: PopulationStudy) -> str:
    """State the pass counts and the scorer's two thresholds.

    The sentence calls the position tolerance "one clock spacing", so a
    tolerance other than the head lattice's spacing is refused.
    """
    p, m = _acceptance_limits(study)
    spacing = clock_spacing()
    if p != spacing:
        raise ValueError(
            f"the position error tolerance, {p!r}, must be one clock spacing, "
            f"{spacing!r}"
        )
    bands = stratum_summary(study)
    n = bands[0].n
    if any(b.n != n for b in bands):
        raise ValueError(
            f"the range bands must all have the same size, not {[b.n for b in bands]}"
        )
    *first, last = (str(b.successes) for b in bands)
    counts = ", ".join(first) + f" and {last}"
    q = p / ECHO_R_HEAD
    return (
        f"Nearest band first, {counts} of the {n} cases in each band passed, where "
        f"passing means a straight-line position error of at most {p:g} in model "
        f"units (one clock spacing, about {q:.2f} head circumradii) and a mass "
        f"error of at most {m:g}."
    )


def direction_sentence(study: PopulationStudy) -> str:
    """State the direction-error median and middle half of each band."""
    bands = "; ".join(
        f"{median:.1f}° ({q25:.1f}–{q75:.1f}°)"
        for q25, median, q75 in (b.direction for b in band_errors(study))
    )
    return (
        "Median angle between the estimated and true directions, nearest band first, "
        f"with the middle half of cases in brackets: {bands}."
    )


def distance_sentence(study: PopulationStudy) -> str:
    """State the relative radial-error median and middle half of each band."""
    bands = "; ".join(
        f"{100 * median:.0f}% ({100 * q25:.0f}–{100 * q75:.0f}%)"
        for q25, median, q75 in (b.distance for b in band_errors(study))
    )
    return (
        "Median error in the estimated distance, as a share of the true distance, "
        f"nearest band first, with the middle half of cases in brackets: {bands}."
    )


def reach_verdict_sentence(study: PopulationStudy) -> str:
    """State the farthest majority band and the largest direction-error median."""
    bands = band_errors(study)
    farthest = next((b for b in reversed(bands) if 2 * b.successes > b.n), None)
    if farthest is None:
        counts = ", ".join(f"{b.successes} of {b.n}" for b in bands)
        raise ValueError(
            f"no range band has a majority of cases passing: {counts} passed"
        )
    largest = max(b.direction[1] for b in bands)
    return (
        "In this sample, the farthest band in which most cases passed was "
        f"{farthest.lower:.2f} to {farthest.upper:.2f} head circumradii, where "
        f"{farthest.successes} of {farthest.n} passed, and the largest median "
        f"direction error in any band was {largest:.1f}°."
    )


def population_mass_sentence(
    study: PopulationStudy, manifest: Mapping[str, object]
) -> str:
    """State what the mass threshold and the observed failures imply here."""
    population = cast(Mapping[str, object], manifest["population"])
    mass = cast(Mapping[str, object], population["mass"])
    lo, hi = cast(tuple[float, float], mass["bounds"])
    guess = (lo + hi) / 2
    p, m = _acceptance_limits(study)
    if max(guess - lo, hi - guess) > m:
        raise ValueError(
            f"the midpoint mass guess {guess!r} fails at a population bound: it "
            f"is more than the mass tolerance {m!r} from one of {lo!r} and {hi!r}"
        )
    rejected = [case for case in study.cases if case.mass_error > m]
    for case in rejected:
        if case.position_error <= p:
            raise ValueError(
                f"case {case.case_id} passed on position (error "
                f"{case.position_error!r}, tolerance {p!r}) but failed on mass "
                f"(error {case.mass_error!r}, tolerance {m!r})"
            )
    return (
        f"In the population study, a fixed guess of {guess:.2f}, halfway between "
        f"the population’s mass bounds of {lo:.2f} and {hi:.2f}, would pass the "
        f"mass check for every mass between them. The check rejected {len(rejected)} "
        f"of the {len(study.cases)} estimates, but every case that placed the mass "
        f"within {_model_units(p)} of its true position also passed on mass, so in "
        "this study a case passed exactly when it passed on position."
    )


def _model_units(length: float) -> str:
    """``length`` in model units, as ``:g`` prints it: "1 model unit", else
    "0.5 model units"."""
    return f"{length:g} model unit" + ("" if length == 1 else "s")
