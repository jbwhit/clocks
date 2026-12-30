"""Reporting helpers for the echolocation resolution-vs-range study.

Lives in the package (not scripts/) so tests and the Quarto page can
import it; the scan script stays a thin CLI (same reasoning as
clocks._scenarios).
"""

import math
import statistics
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.ticker import NullLocator
from scipy.stats import spearmanr

from clocks._calibration import (
    build_study_document,
    control_grid_from_cells,
    validate_echo_results,
    write_study,
)
from clocks._calibration import (
    load_study as load_study,
)
from clocks._scenarios import (
    ECHO_FAR_STD_FACTOR,
    ECHO_M_TRUE,
    ECHO_MASS_RANGE,
    ECHO_NOISE_STD,
    ECHO_PASS_MASS_TOL,
    ECHO_PASS_POS_TOL,
    EchoRunResult,
    build_head_lattice,
    echo_mass_config,
)
from clocks._style import Palette, save_png, style
from clocks.physics import clock_rates

# The range-study figure draws its median error to the right of each range and
# its median spread to the left, both by one factor: at most this one, and
# smaller when ranges are close together.
MEDIAN_OFFSET = 1.04


def snr_table(
    ranges: Sequence[float],
    *,
    m_true: float = ECHO_M_TRUE,
    noise_std: float = ECHO_NOISE_STD,
) -> list[dict]:
    """Noise-free centered signal magnitude per range (spec section 3).

    Pure forward-model evaluation. The signal is the largest absolute
    mean-centred clock rate. The site page's falloff cell plots the largest
    absolute component of the rates in the chosen orthonormal contrasts
    (``Q @ rates``) instead, so its numbers differ from this table's.
    """
    head = build_head_lattice()
    table = []
    for range_r in ranges:
        rates = clock_rates(echo_mass_config(range_r, m_true), head)
        signal = float(np.max(np.abs(rates - rates.mean())))
        table.append(
            {
                "range_r": float(range_r),
                "signal": signal,
                "signal_over_noise": signal / noise_std,
            }
        )
    return table


def save_study(
    path: Path,
    *,
    seed_block: int,
    seeds: Sequence[int],
    control_cells: Sequence[tuple[float, int, float]],
    ranges: Sequence[float],
    results: Sequence[EchoRunResult],
) -> None:
    """Write exact echo scan evidence in the shared deterministic schema."""
    expected_tuples = {
        (ess_target, steps, scale, float(range_r), int(seed))
        for ess_target, steps, scale in control_cells
        for range_r in ranges
        for seed in seeds
    }
    validate_echo_results(results, expected_tuples=expected_tuples)
    study = build_study_document(
        study="echolocation_range",
        seed_block=seed_block,
        seeds=seeds,
        control_grid=control_grid_from_cells(control_cells),
        tolerances={
            "position_error_max": ECHO_PASS_POS_TOL,
            "mass_error_max": ECHO_PASS_MASS_TOL,
            "far_std_factor_min": ECHO_FAR_STD_FACTOR,
        },
        ranges=ranges,
        results=results,
    )
    write_study(path, study)


def summarize(results: list[dict]) -> list[dict]:
    """Per-range medians and pass counts, sorted by range."""
    by_range: dict[float, list[dict]] = {}
    for result in results:
        by_range.setdefault(result["range_r"], []).append(result)
    summary = []
    for range_r in sorted(by_range):
        cell = by_range[range_r]
        summary.append(
            {
                "range_r": range_r,
                "n_pass": sum(r["passed"] for r in cell),
                "n_runs": len(cell),
                "med_position_error": statistics.median(
                    r["position_error"] for r in cell
                ),
                "med_mass_error": statistics.median(r["mass_error"] for r in cell),
                "med_pos_std": statistics.median(r["pos_std"] for r in cell),
                "med_mass_std": statistics.median(r["mass_std"] for r in cell),
            }
        )
    return summary


def _spearman(xs: Sequence[float], ys: Sequence[float], label: str) -> float:
    if len(xs) < 2:
        raise ValueError(f"{label} needs at least 2 observations, got {len(xs)}")
    if len(set(xs)) < 2 or len(set(ys)) < 2:
        raise ValueError(f"{label} correlation is undefined on constant input")
    value = float(spearmanr(xs, ys).statistic)
    if not math.isfinite(value):
        raise ValueError(f"{label} Spearman correlation is not finite: {value!r}")
    return value


def error_spread_correlations(
    study: Mapping[str, Any], range_r: float | None = None
) -> tuple[float, float]:
    """Spearman correlations of position and mass error with posterior s.d.

    Computed across all runs when ``range_r`` is None, or across the runs at
    that single range.
    """
    results = study["results"]
    if range_r is None:
        runs = list(results)
        scope = ""
    else:
        runs = [run for run in results if run["range_r"] == range_r]
        scope = f" at range {range_r:g}"
    pos_corr = _spearman(
        [run["position_error"] for run in runs],
        [run["pos_std"] for run in runs],
        f"position error vs spread{scope}",
    )
    mass_corr = _spearman(
        [run["mass_error"] for run in runs],
        [run["mass_std"] for run in runs],
        f"mass error vs spread{scope}",
    )
    return pos_corr, mass_corr


def range_spread_sentence(study: Mapping[str, Any]) -> str:
    """Report the growth in median claimed position spread alongside rising error."""
    summary = summarize(study["results"])
    if len(summary) < 2:
        raise ValueError(
            f"range_spread_sentence needs at least 2 ranges, got {len(summary)}"
        )
    closest, farthest = summary[0], summary[-1]
    if closest["med_pos_std"] <= 0:
        raise ValueError(
            "the closest range's median position spread must be positive, got "
            f"{closest['med_pos_std']!r}"
        )
    spread_ratio = farthest["med_pos_std"] / closest["med_pos_std"]
    if not math.isfinite(spread_ratio) or float(f"{spread_ratio:.0f}") < 2:
        raise ValueError(
            "the median claimed position spread does not grow at least about "
            f"2-fold from the closest range to the farthest: its ratio is "
            f"{spread_ratio!r} ({closest['med_pos_std']!r} at "
            f"{closest['range_r']:g} circumradii, {farthest['med_pos_std']!r} "
            f"at {farthest['range_r']:g})"
        )
    if not (farthest["med_position_error"] > closest["med_position_error"]):
        raise ValueError(
            "the median position error is not strictly higher at the farthest "
            f"range than at the closest: {farthest['med_position_error']!r} at "
            f"{farthest['range_r']:g} vs {closest['med_position_error']!r} at "
            f"{closest['range_r']:g}"
        )
    ranges = [row["range_r"] for row in summary]
    std_trend = _spearman(
        ranges,
        [row["med_pos_std"] for row in summary],
        "median position spread vs range",
    )
    if not (std_trend > 0):
        raise ValueError(
            "median position spread is not positively correlated with range: "
            f"Spearman correlation is {std_trend!r}"
        )
    error_trend = _spearman(
        ranges,
        [row["med_position_error"] for row in summary],
        "median position error vs range",
    )
    if not (error_trend > 0):
        raise ValueError(
            "median position error is not positively correlated with range: "
            f"Spearman correlation is {error_trend!r}"
        )
    return (
        "From the closest range to the farthest, the filter’s median claimed "
        f"position spread grows about {spread_ratio:.0f}-fold alongside "
        "rising median position error."
    )


def _unique_extreme_index(
    runs: Sequence[Mapping[str, Any]], key: str, *, want_max: bool
) -> int:
    values = [run[key] for run in runs]
    target = max(values) if want_max else min(values)
    indices = [i for i, value in enumerate(values) if value == target]
    if len(indices) != 1:
        kind = "maximum" if want_max else "minimum"
        raise ValueError(f"tied {kind} {key} ({target!r}) across {len(indices)} runs")
    return indices[0]


def paired_spread_sentence(study: Mapping[str, Any]) -> str:
    """Report the error-vs-spread reversal inside the two farthest ranges."""
    results = study["results"]
    summary = summarize(results)
    if len(summary) < 2:
        raise ValueError(
            f"paired_spread_sentence needs at least 2 ranges, got {len(summary)}"
        )
    ranges = [row["range_r"] for row in summary]
    far_near, farthest = ranges[-2:]

    overall_pos, overall_mass = error_spread_correlations(study)
    if not (overall_pos > 0):
        raise ValueError(
            "overall position error-vs-spread Spearman correlation must be "
            f"positive, got {overall_pos!r}"
        )
    if not (overall_mass > 0):
        raise ValueError(
            "overall mass error-vs-spread Spearman correlation must be "
            f"positive, got {overall_mass!r}"
        )

    for far_range in (far_near, farthest):
        far_pos, far_mass = error_spread_correlations(study, far_range)
        if not (far_pos < 0):
            raise ValueError(
                f"position error-vs-spread Spearman correlation at range "
                f"{far_range:g} must be negative, got {far_pos!r}"
            )
        if not (far_mass < 0):
            raise ValueError(
                f"mass error-vs-spread Spearman correlation at range "
                f"{far_range:g} must be negative, got {far_mass!r}"
            )

    far_near_runs = [run for run in results if run["range_r"] == far_near]
    max_err_idx = _unique_extreme_index(far_near_runs, "position_error", want_max=True)
    min_std_idx = _unique_extreme_index(far_near_runs, "pos_std", want_max=False)
    if max_err_idx != min_std_idx:
        raise ValueError(
            f"at range {far_near:g}, the run with the largest position error "
            "did not claim the smallest spread"
        )
    min_err_idx = _unique_extreme_index(far_near_runs, "position_error", want_max=False)
    max_std_idx = _unique_extreme_index(far_near_runs, "pos_std", want_max=True)
    if min_err_idx != max_std_idx:
        raise ValueError(
            f"at range {far_near:g}, the run with the smallest position error "
            "did not claim the largest spread"
        )

    worst = far_near_runs[max_err_idx]
    best = far_near_runs[min_err_idx]
    return (
        "Pairing each run’s error with its own claimed spread reverses the "
        f"story inside the two farthest ranges. Overall across all "
        f"{len(results)} runs, larger errors go with wider spreads, yet "
        "inside both far ranges larger errors tend to come with smaller "
        f"spreads. At {far_near:g} circumradii, the run with the largest "
        f"position error ({worst['position_error']:.2f} model units) claimed "
        f"the smallest spread ({worst['pos_std']:.2f}), while the run with "
        f"the smallest error ({best['position_error']:.2f}) claimed the "
        f"largest spread ({best['pos_std']:.2f})."
    )


def range_mass_sentence(study: Mapping[str, Any]) -> str:
    """Report the nominal prior midpoint's error after checking the study truth."""
    for index, run in enumerate(study["results"]):
        mass_error = abs(run["mean"][3] - ECHO_M_TRUE)
        if run["mass_error"] != mass_error:
            raise ValueError(
                f"Range study result {index} mass_error {run['mass_error']} differs "
                f"from {mass_error} computed with ECHO_M_TRUE={ECHO_M_TRUE}"
            )

    lower_mass, upper_mass = ECHO_MASS_RANGE
    guess = (lower_mass + upper_mass) / 2
    error = abs(guess - ECHO_M_TRUE)
    tolerance = study["tolerances"]["mass_error_max"]
    if error > tolerance:
        raise ValueError(
            f"Nominal prior midpoint error {error} exceeds mass tolerance {tolerance}"
        )

    return (
        "In the range study, a fixed guess halfway across the prior’s nominal "
        f"mass range, {guess:.4f}, would sit {error:.4f} from the true mass of "
        f"{ECHO_M_TRUE:.3f}, inside the mass tolerance of {tolerance:g}."
    )


def range_study_figure(study: Mapping[str, Any], colors: Palette) -> Figure:
    """Position and mass error against range, with each run and the pass limits.

    Each panel shows every run's error, the median error and the median
    posterior standard deviation at each range, and the study's pass limit; the
    top panel also counts the runs within both limits. So that neither hides the
    other, the median spread is drawn at the range divided by a factor and the
    median error at the range multiplied by it; both are medians at that range.
    The factor is at most ``MEDIAN_OFFSET``, and smaller when ranges are close
    together.

    Draws with the rcParams in force: call it inside ``with style(theme) as
    colors:``. It never shows, saves or closes the figure it returns.
    """
    results = study["results"]
    tolerances = study["tolerances"]
    summary = summarize(results)
    ranges = [row["range_r"] for row in summary]
    fig, (ax_pos, ax_mass) = plt.subplots(2, 1, figsize=(7.5, 5.4), sharex=True)
    panels = (
        (
            ax_pos,
            "position-error",
            "position error (model units)",
            "position_error",
            "pos_std",
        ),
        (
            ax_mass,
            "mass-error",
            "mass error (model units)",
            "mass_error",
            "mass_std",
        ),
    )
    for ax, gid, label, key, spread_key in panels:
        ax.set_gid(gid)
        tolerance = tolerances[f"{key}_max"]
        ax.plot(
            [r["range_r"] for r in results],
            [r[key] for r in results],
            color=colors.ink,
            marker="o",
            markersize=4,
            linestyle="none",
            alpha=0.35,
            gid="runs",
        )
        _plot_medians(ax, colors, summary, key, spread_key)
        ax.axhline(
            tolerance,
            color=colors.threshold,
            linestyle="--",
            gid="limit",
        )
        ax.set_yscale("log")
        ax.set_ylabel(label)
        ax.annotate(
            f"limit {tolerance}",
            xy=(0.0, tolerance),
            xycoords=("axes fraction", "data"),
            xytext=(4, 3),
            textcoords="offset points",
            color=colors.threshold,
            ha="left",
            va="bottom",
        )
    ax_mass.set_xscale("log")
    ax_mass.xaxis.set_minor_locator(NullLocator())
    ax_mass.set_xticks(ranges, [f"{range_r:g}" for range_r in ranges])
    ax_mass.set_xlabel("range (circumradii)")
    _label_lines(ax_pos, colors, summary)
    _label_pass_counts(ax_pos, colors, results, tolerances, ranges)
    return fig


def _median_offset(ranges: Sequence[float]) -> float:
    """The factor for ascending, distinct ``ranges``: capped at a quarter of the
    closest log gap, so that every median stays nearer its own range."""
    gaps = (far / near for near, far in zip(ranges, ranges[1:], strict=False))
    return min([MEDIAN_OFFSET, *(gap**0.25 for gap in gaps)])


def _plot_medians(
    ax: Axes, colors: Palette, summary: list[dict], key: str, spread_key: str
) -> None:
    """Draw the median spread and median error, each a line and its markers, set
    slightly apart in range so that neither marker hides the other."""
    ranges = [row["range_r"] for row in summary]
    offset = _median_offset(ranges)
    error = (
        "median-error",
        [range_r * offset for range_r in ranges],
        [row[f"med_{key}"] for row in summary],
        colors.ink,
        "o",
    )
    spread = (
        "median-spread",
        [range_r / offset for range_r in ranges],
        [row[f"med_{spread_key}"] for row in summary],
        colors.belief,
        "s",
    )
    for gid, x, y, color, _ in (error, spread):
        # marker="None" so a caller's lines.marker cannot reach the lines.
        ax.plot(
            x,
            y,
            color=color,
            linestyle="-",
            marker="None",
            zorder=2,
            gid=f"{gid}-line",
        )
    # Markers above both lines, and the circles drawn after the squares.
    for gid, x, y, color, marker in (spread, error):
        ax.plot(x, y, color=color, marker=marker, linestyle="none", zorder=2.2, gid=gid)


def _label_lines(ax: Axes, colors: Palette, summary: list[dict]) -> None:
    """Direct labels at the middle range: the spread up and left of its line,
    the error down and right of its own, where nothing else is drawn."""
    # The middle range: on the committed study the two lines are furthest apart
    # there, so the labels sit clear of both.
    first = summary[max(0, len(summary) // 2 - 1)]
    ax.annotate(
        "median posterior s.d.",
        xy=(first["range_r"], first["med_pos_std"]),
        xytext=(-8, 10),
        textcoords="offset points",
        color=colors.belief,
        ha="right",
        va="bottom",
    )
    ax.annotate(
        "median error",
        xy=(first["range_r"], first["med_position_error"]),
        xytext=(10, -12),
        textcoords="offset points",
        color=colors.ink,
        ha="left",
        va="top",
    )


def _label_pass_counts(
    ax: Axes,
    colors: Palette,
    results: list[dict],
    tolerances: Mapping[str, Any],
    ranges: list[float],
) -> None:
    """Counts of runs within both limits, in a row just above the axes."""
    for range_r in ranges:
        count = sum(
            r["position_error"] <= tolerances["position_error_max"]
            and r["mass_error"] <= tolerances["mass_error_max"]
            for r in results
            if r["range_r"] == range_r
        )
        ax.text(
            range_r,
            1.02,
            str(count),
            transform=ax.get_xaxis_transform(),
            color=colors.muted,
            ha="center",
            va="bottom",
            gid="pass-count",
        )
    ax.text(
        0.0,
        1.13,
        "runs within both limits",
        transform=ax.transAxes,
        color=colors.muted,
        ha="left",
        va="bottom",
        gid="pass-count-label",
    )


def _zoom_bounds(values: Sequence[float]) -> tuple[float, float]:
    """Positive linear bounds around ``values``, matching the far zoom box."""
    if not values:
        raise ValueError("zoom bounds require at least one value")
    for value in values:
        if not (math.isfinite(value) and value > 0):
            raise ValueError(
                f"zoom bounds require finite positive values, got {value!r}"
            )
    lo = min(values)
    hi = max(values)
    span = hi - lo
    return float(max(0.5 * lo, lo - 0.05 * span)), float(hi + 0.05 * span)


def paired_spread_figure(study: Mapping[str, Any], colors: Palette) -> Figure:
    """Draw each run's position and mass error against its own claimed spread.

    Top row: all runs on log-log axes, with a dashed ``y = x`` equality line
    and a dotted box marking the far-range zoom region. Bottom row: the two
    farthest ranges enlarged on linear axes, omitting nearer-range points.

    Draws with the rcParams in force: call it inside ``with style(theme) as
    colors:``. It never shows, saves or closes the figure it returns.
    """
    results = study["results"]
    summary = summarize(results)
    if len(summary) < 2:
        raise ValueError(
            f"paired_spread_figure needs at least 2 ranges, got {len(summary)}"
        )
    for index, run in enumerate(results):
        for key in ("pos_std", "position_error", "mass_std", "mass_error"):
            value = run[key]
            if not (math.isfinite(value) and value > 0):
                raise ValueError(
                    f"paired_spread_figure requires finite positive {key}, "
                    f"got {value!r} at result {index}"
                )

    ranges = [row["range_r"] for row in summary]
    near_ranges = ranges[:-2]
    far_near, farthest = ranges[-2], ranges[-1]
    near_runs = [run for run in results if run["range_r"] < far_near]
    far_near_runs = [run for run in results if run["range_r"] == far_near]
    farthest_runs = [run for run in results if run["range_r"] == farthest]
    far_runs = [*far_near_runs, *farthest_runs]

    if len(near_ranges) > 1:
        near_label = f"{near_ranges[0]:g}–{near_ranges[-1]:g} circumradii"
    elif len(near_ranges) == 1:
        near_label = f"{near_ranges[0]:g} circumradii"
    else:
        near_label = "nearer ranges"
    far_near_label = f"{far_near:g} circumradii"
    farthest_label = f"{farthest:g} circumradii"

    fig, ((ax_pos_all, ax_mass_all), (ax_pos_far, ax_mass_far)) = plt.subplots(
        2, 2, figsize=(7.5, 5.4)
    )
    columns = (
        (
            ax_pos_all,
            ax_pos_far,
            "paired-position-all",
            "paired-position-far",
            "pos_std",
            "position_error",
            "position",
            "claimed position s.d. (model units)",
            "position error (model units)",
            True,
        ),
        (
            ax_mass_all,
            ax_mass_far,
            "paired-mass-all",
            "paired-mass-far",
            "mass_std",
            "mass_error",
            "mass",
            "claimed mass s.d. (model units)",
            "mass error (model units)",
            False,
        ),
    )

    for (
        ax_all,
        ax_far,
        all_gid,
        far_gid,
        spread_key,
        error_key,
        quantity,
        xlabel,
        ylabel,
        is_left,
    ) in columns:
        ax_all.set_gid(all_gid)
        ax_far.set_gid(far_gid)
        x_lo, x_hi = _zoom_bounds([run[spread_key] for run in far_runs])
        y_lo, y_hi = _zoom_bounds([run[error_key] for run in far_runs])

        ax_all.set_xscale("log")
        ax_all.set_yscale("log")
        ax_all.scatter(
            [run[spread_key] for run in near_runs],
            [run[error_key] for run in near_runs],
            marker="o",
            color=colors.belief,
            alpha=0.45,
            s=18,
            linewidths=0,
            label=near_label if is_left else None,
            gid="near-runs",
        )
        ax_all.scatter(
            [run[spread_key] for run in far_near_runs],
            [run[error_key] for run in far_near_runs],
            marker="s",
            color=colors.belief_alt,
            alpha=0.9,
            s=22,
            linewidths=0,
            zorder=3,
            label=far_near_label if is_left else None,
            gid="far-near-runs",
        )
        ax_all.scatter(
            [run[spread_key] for run in farthest_runs],
            [run[error_key] for run in farthest_runs],
            marker="D",
            color=colors.truth,
            alpha=0.9,
            s=22,
            linewidths=0,
            zorder=4,
            label=farthest_label if is_left else None,
            gid="farthest-runs",
        )
        ax_all.plot(
            [x_lo, x_hi, x_hi, x_lo, x_lo],
            [y_lo, y_lo, y_hi, y_hi, y_lo],
            color=colors.grid,
            linestyle=":",
            zorder=2,
            gid="far-zoom-box",
        )
        ax_all.autoscale_view()
        top_x_lo, top_x_hi = ax_all.get_xlim()
        top_y_lo, top_y_hi = ax_all.get_ylim()
        top_eq_lo = max(top_x_lo, top_y_lo)
        top_eq_hi = min(top_x_hi, top_y_hi)
        if top_eq_lo < top_eq_hi:
            ax_all.plot(
                [top_eq_lo, top_eq_hi],
                [top_eq_lo, top_eq_hi],
                color=colors.threshold,
                linestyle="--",
                zorder=1,
                label="error = spread" if is_left else None,
                gid="equality",
            )
        ax_all.set_xlim(top_x_lo, top_x_hi)
        ax_all.set_ylim(top_y_lo, top_y_hi)
        ax_all.set_title(f"{quantity} (all ranges)")
        ax_all.set_xlabel(xlabel)
        ax_all.set_ylabel(ylabel)

        ax_far.scatter(
            [run[spread_key] for run in far_near_runs],
            [run[error_key] for run in far_near_runs],
            marker="s",
            color=colors.belief_alt,
            edgecolors=colors.background,
            linewidths=0.5,
            alpha=0.9,
            s=18,
            zorder=3,
            gid="far-near-runs",
        )
        ax_far.scatter(
            [run[spread_key] for run in farthest_runs],
            [run[error_key] for run in farthest_runs],
            marker="D",
            color=colors.truth,
            edgecolors=colors.background,
            linewidths=0.5,
            alpha=0.9,
            s=18,
            zorder=4,
            gid="farthest-runs",
        )
        far_eq_lo = max(x_lo, y_lo)
        far_eq_hi = min(x_hi, y_hi)
        if far_eq_lo < far_eq_hi:
            ax_far.plot(
                [far_eq_lo, far_eq_hi],
                [far_eq_lo, far_eq_hi],
                color=colors.threshold,
                linestyle="--",
                zorder=1,
                gid="equality",
            )
        ax_far.set_xlim(x_lo, x_hi)
        ax_far.set_ylim(y_lo, y_hi)
        ax_far.set_title(f"{quantity} ({far_near:g} and {farthest:g} circumradii)")
        ax_far.set_xlabel(xlabel)
        ax_far.set_ylabel(ylabel)

    ax_pos_all.legend(loc="upper left")
    return fig


def write_summary_figure(study: dict, png_path: Path) -> None:
    """Write the range-study figure, light theme, as the site shows it."""
    fig = None
    try:
        with style("light") as colors:
            fig = range_study_figure(study, colors)
            save_png(fig, png_path)
    finally:
        if fig is not None:
            plt.close(fig)
