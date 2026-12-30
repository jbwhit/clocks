"""Direction and distance errors in the population study, and their summaries."""

from __future__ import annotations

import math
from collections.abc import Mapping
from typing import TYPE_CHECKING, NamedTuple, cast

import numpy as np
from numpy.typing import NDArray
from scipy.stats import pearsonr, spearmanr

from clocks._population_study import PopulationStudy, stratum_summary
from clocks._reliability import RELIABILITY_RANGE_STRATUM_EDGES
from clocks._scenarios import ECHO_MASS_RANGE, ECHO_R_HEAD, build_head_lattice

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
    """A band's edges, counts, error quartiles (q25, median, q75), and Wilson bounds."""

    lower: float
    upper: float
    n: int
    successes: int
    direction: tuple[float, float, float]
    distance: tuple[float, float, float]
    wilson_lower: float
    wilson_upper: float


class _ZeroPosition(ValueError):
    def __init__(self, row: int) -> None:
        self.row = row
        super().__init__(f"zero position norm at row {row}")


def angle_and_distance_error(
    truth: NDArray, estimate: NDArray
) -> tuple[NDArray, NDArray]:
    """Return the angle in degrees and the signed relative radial error for each row."""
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
    distance = (estimate_norm - true_norm) / true_norm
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
                wilson_lower=summary.wilson_lower,
                wilson_upper=summary.wilson_upper,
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
    nonpositive = np.flatnonzero(~(errors.direction_deg > 0.0))
    if nonpositive.size:
        index = int(nonpositive[0])
        case_id = study.cases[index].case_id
        raise ValueError(
            f"direction error must be positive on a log axis: case {case_id} "
            f"has {float(errors.direction_deg[index])!r}"
        )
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

    direction.set_yscale("log")
    dir_lo = float(errors.direction_deg.min())
    dir_hi = float(errors.direction_deg.max())
    direction.set_ylim(dir_lo / 1.4, dir_hi * 1.4)

    distance.axhline(0.0, color=colors.threshold, linestyle="--", gid="zero-distance")
    dist_lo = min(0.0, float(errors.distance_error.min()))
    dist_hi = max(0.0, float(errors.distance_error.max()))
    span = (dist_hi - dist_lo) or 1.0
    distance.set_ylim(dist_lo - 0.06 * span, dist_hi + 0.08 * span)

    distance.set_xscale("log")
    distance.set_xlim(edges[0], edges[-1])
    distance.xaxis.set_minor_locator(NullLocator())
    distance.set_xticks(list(edges), [f"{edge:.2f}" for edge in edges])
    distance.set_xlabel("range (head circumradii)")
    direction.set_ylabel("direction error (degrees)")
    distance.set_ylabel("signed distance error (fraction of true)")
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


def _signed_percent(fraction: float) -> str:
    """Round ``100 * fraction`` to an integer and sign it with ``+`` or ``−``."""
    percent = round(100 * fraction)
    if percent > 0:
        return f"+{percent}"
    if percent < 0:
        return f"−{-percent}"
    return "0"


def distance_sentence(study: PopulationStudy) -> str:
    """State the signed relative radial-error median and middle half of each band."""
    bands = "; ".join(
        f"{_signed_percent(median)}% "
        f"({_signed_percent(q25)} to {_signed_percent(q75)}%)"
        for q25, median, q75 in (b.distance for b in band_errors(study))
    )
    return (
        "Median signed distance error, as a share of the true distance (positive "
        "means too far), nearest band first, with the middle half in brackets: "
        f"{bands}."
    )


def saturation_sentence(study: PopulationStudy) -> str:
    """Explain why a smaller far-band percentage error need not mean better sensing."""
    b4_cases = [case for case in study.cases if case.stratum_index == 4]
    b5_cases = [case for case in study.cases if case.stratum_index == 5]
    if not b4_cases or not b5_cases:
        raise ValueError(
            f"Bands 4 and 5 must both be non-empty, got {len(b4_cases)} and "
            f"{len(b5_cases)} cases"
        )

    errors = case_errors(study)
    b4_mask = errors.stratum == 4
    b5_mask = errors.stratum == 5
    err_b4 = errors.distance_error[b4_mask]
    err_b5 = errors.distance_error[b5_mask]

    truth = np.array([case.truth_position for case in study.cases], dtype=np.float64)
    estimate = np.array([case.mean[:3] for case in study.cases], dtype=np.float64)
    true_r = np.linalg.norm(truth, axis=1) / ECHO_R_HEAD
    est_r = np.linalg.norm(estimate, axis=1) / ECHO_R_HEAD

    true_r_b4, est_r_b4 = true_r[b4_mask], est_r[b4_mask]
    true_r_b5, est_r_b5 = true_r[b5_mask], est_r[b5_mask]

    n_b4, n_b5 = len(true_r_b4), len(true_r_b5)
    over_b4 = int(np.sum(est_r_b4 > true_r_b4))
    over_b5 = int(np.sum(est_r_b5 > true_r_b5))
    if not (over_b4 > n_b4 / 2):
        raise ValueError(
            f"Band 4 did not overestimate a majority of cases: {over_b4} of {n_b4}"
        )
    if not (over_b5 > n_b5 / 2):
        raise ValueError(
            f"Band 5 did not overestimate a majority of cases: {over_b5} of {n_b5}"
        )

    med_err_b4 = float(np.median(err_b4))
    med_err_b5 = float(np.median(err_b5))
    if not (0.0 < med_err_b5 < med_err_b4):
        raise ValueError(
            "Band 5 median signed distance error is not strictly between 0 and "
            f"Band 4's: {med_err_b5!r} vs {med_err_b4!r}"
        )

    med_est_b4 = float(np.median(est_r_b4))
    r_far = float(np.median(est_r_b5))
    if not (r_far > med_est_b4):
        raise ValueError(
            "Band 5 median estimated radius does not exceed Band 4's: "
            f"{r_far!r} vs {med_est_b4!r}"
        )

    med_true_b4 = float(np.median(true_r_b4))
    med_true_b5 = float(np.median(true_r_b5))
    if not (med_true_b4 < med_true_b5):
        raise ValueError(
            "Band 5 median true radius does not exceed Band 4's: "
            f"{med_true_b5!r} vs {med_true_b4!r}"
        )
    if not (med_true_b5 < r_far):
        raise ValueError(
            f"Band 5 median true radius is not below r_far: {med_true_b5!r} vs "
            f"{r_far!r}"
        )

    const_err_b4 = float(np.median((r_far - true_r_b4) / true_r_b4))
    const_err_b5 = float(np.median((r_far - true_r_b5) / true_r_b5))
    if not (0.0 < const_err_b5 < const_err_b4):
        raise ValueError(
            "Band 5 constant-distance error is not strictly between 0 and "
            f"Band 4's: {const_err_b5!r} vs {const_err_b4!r}"
        )

    if true_r_b5.size < 2 or float(np.ptp(true_r_b5)) == 0.0:
        raise ValueError("Band 5 true radii have zero variance")

    if float(np.ptp(est_r_b5)) == 0.0:
        pearson = 0.0
        spearman = 0.0
    else:
        pearson = float(pearsonr(true_r_b5, est_r_b5).statistic)
        spearman = float(spearmanr(true_r_b5, est_r_b5).statistic)
        if not (math.isfinite(pearson) and math.isfinite(spearman)):
            raise ValueError(
                f"Band 5 estimated-vs-true radius correlation is not finite: "
                f"pearson={pearson!r}, spearman={spearman!r}"
            )
    if not (abs(pearson) < 0.5 and abs(spearman) < 0.5):
        raise ValueError(
            f"Band 5 estimates track true distance too closely: "
            f"pearson={pearson:.3f}, spearman={spearman:.3f}"
        )

    return (
        "A smaller percentage error in the farthest band need not mean better "
        "range sensing. In the two farthest bands, the filter placed the mass "
        f"too far out in {over_b4 + over_b5} of {n_b4 + n_b5} cases. Its median "
        f"estimates were {med_est_b4:.2f} and {r_far:.2f} head circumradii. "
        f"Even a fixed guess of {r_far:.2f} head circumradii for every case in "
        "both bands would also show a drop: its median error falls from "
        f"{_signed_percent(const_err_b4)}% in the second-farthest band to "
        f"{_signed_percent(const_err_b5)}% in the farthest. "
        "The median true distance in the farthest band is closer to that guess."
    )


def reach_verdict_sentence(study: PopulationStudy) -> str:
    """State the farthest majority band, its Wilson interval, and the largest
    direction-error median."""
    bands = band_errors(study)
    farthest = next((b for b in reversed(bands) if 2 * b.successes > b.n), None)
    if farthest is None:
        counts = ", ".join(f"{b.successes} of {b.n}" for b in bands)
        raise ValueError(
            f"no range band has a majority of cases passing: {counts} passed"
        )
    largest = max(b.direction[1] for b in bands)
    rate = farthest.successes / farthest.n
    open_clause = (
        ", leaving it open whether the true rate beats half"
        if farthest.wilson_lower <= 0.5 <= farthest.wilson_upper
        else ""
    )
    return (
        "In this sample, the farthest band where most cases passed was "
        f"{farthest.lower:.2f} to {farthest.upper:.2f} head circumradii: "
        f"{farthest.successes} of {farthest.n} passed ({100 * rate:.0f}%; "
        f"95% Wilson interval {100 * farthest.wilson_lower:.0f}% to "
        f"{100 * farthest.wilson_upper:.0f}%){open_clause}. "
        f"The largest median direction error was {largest:.1f}°."
    )


def population_mass_sentence(
    study: PopulationStudy, manifest: Mapping[str, object]
) -> str:
    """State how two fixed mass guesses and the filter fare on the mass check."""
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
    for case in study.cases:
        if not (abs(guess - case.mass) <= m):
            raise ValueError(
                f"the midpoint mass guess {guess!r} fails case {case.case_id}: "
                f"|{guess!r} - {case.mass!r}| = {abs(guess - case.mass)!r} "
                f"exceeds mass tolerance {m!r}"
            )
    for case in study.cases:
        if case.mass_error > m and case.position_error <= p:
            raise ValueError(
                f"case {case.case_id} passed on position (error "
                f"{case.position_error!r}, tolerance {p!r}) but failed on mass "
                f"(error {case.mass_error!r}, tolerance {m!r})"
            )
    prior_lo, prior_hi = ECHO_MASS_RANGE
    prior_mid = (prior_lo + prior_hi) / 2
    filter_passed = sum(case.mass_error <= m for case in study.cases)
    prior_passed = sum(abs(prior_mid - case.mass) <= m for case in study.cases)
    if not (prior_passed < filter_passed):
        raise ValueError(
            f"the prior midpoint mass guess ({prior_mid:.4f}) passed "
            f"{prior_passed} of {len(study.cases)} cases, not fewer than "
            f"the filter’s {filter_passed}"
        )
    return (
        f"In the population study, guessing {guess:.2f} — halfway between its "
        f"mass bounds of {lo:.2f} and {hi:.2f} — passes every case on mass, "
        "though the filter is never given those bounds. The same guess as in "
        f"the range study, {prior_mid:.4f}, passes {prior_passed} of "
        f"{len(study.cases)} cases on mass, against {filter_passed} for the "
        "filter, and every case the filter passed on position also passed on mass."
    )
