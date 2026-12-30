"""Tests for the echolocation study helpers (pure, no inference runs)."""

import math
from copy import deepcopy
from pathlib import Path
from statistics import median
from typing import Any

import matplotlib
import matplotlib.image
import matplotlib.pyplot as plt
import numpy as np
import pytest
from _figure_artists import (
    assert_drawn,
    assert_marks_drawn,
    assert_shown,
    gid_census,
    off_palette,
    one,
    palette_hexes,
    png_size,
    visible_colours,
)
from matplotlib.collections import PathCollection
from matplotlib.colors import to_hex, to_rgb, to_rgba
from matplotlib.lines import Line2D
from matplotlib.markers import MarkerStyle
from matplotlib.ticker import NullLocator

import clocks._echo_study
import clocks.viz
from clocks._echo_study import (
    load_study,
    range_study_figure,
    save_study,
    snr_table,
    summarize,
    write_summary_figure,
)
from clocks._scenarios import (
    ECHO_M_TRUE,
    ECHO_MASS_RANGE,
    ECHO_NOISE_STD,
    EchoRunResult,
    echo_mass_position,
)
from clocks._style import THEMES, palette, style

matplotlib.use("Agg")


def _fake_result(seed: int, range_r: float, err: float) -> EchoRunResult:
    mean = np.append(echo_mass_position(range_r), ECHO_M_TRUE)
    mean[0] += err
    std = np.array([max(err, 0.1), 0.2, 0.4, 0.03])
    return EchoRunResult(
        seed=seed,
        range_r=range_r,
        passed=err <= 1.0,
        mean=mean,
        std=std,
        position_error=err,
        mass_error=0.0,
        pos_std=float(np.linalg.norm(std[:3])),
        mass_std=0.03,
        covered_3sigma=True,
        residual_over_noise=1.2,
        normalized_error=err / 2.0,
        forward_model_evaluations=123,
        ess_target=0.9,
        rejuvenation_steps=1,
        proposal_scale=1.5,
    )


def test_snr_table_decreases_with_range() -> None:
    table = snr_table([2.0, 4.0, 8.0])
    assert [row["range_r"] for row in table] == [2.0, 4.0, 8.0]
    signals = [row["signal"] for row in table]
    assert signals[0] > signals[1] > signals[2] > 0.0
    assert np.isclose(
        table[0]["signal_over_noise"], table[0]["signal"] / ECHO_NOISE_STD
    )


def test_save_load_round_trip(tmp_path: Path) -> None:
    results = [_fake_result(s, 2.0, 0.3) for s in range(3)]
    path = tmp_path / "study.json"
    save_study(
        path,
        seed_block=0,
        seeds=range(3),
        control_cells=[(0.9, 1, 1.5)],
        ranges=[2.0],
        results=results,
    )
    study = load_study(path)
    assert study["schema_version"] == 1
    assert study["study"] == "echolocation_range"
    assert study["seed_block"] == 0
    assert study["seed_role"] == "development"
    assert study["seeds"] == [0, 1, 2]
    assert study["control_grid"] == {
        "ess_target": [0.9],
        "proposal_scale": [1.5],
        "rejuvenation_steps": [1],
    }
    assert study["ranges"] == [2.0]
    assert study["tolerances"] == {
        "far_std_factor_min": 20.0,
        "mass_error_max": 0.04,
        "position_error_max": 1.0,
    }
    assert len(study["results"]) == 3
    loaded = study["results"][0]
    assert loaded["position_error"] == 0.3
    assert loaded["mean"] == pytest.approx(
        [*echo_mass_position(2.0) + np.array([0.3, 0.0, 0.0]), ECHO_M_TRUE]
    )


def test_save_study_validation_preserves_existing_evidence(tmp_path: Path) -> None:
    result = _fake_result(0, 2.0, 0.3)
    result["position_error"] = math.inf
    path = tmp_path / "study.json"
    path.write_bytes(b"existing evidence\n")

    with pytest.raises(ValueError, match="position_error.*finite"):
        save_study(
            path,
            seed_block=0,
            seeds=[0],
            control_cells=[(0.9, 1, 1.5)],
            ranges=[2.0],
            results=[result],
        )

    assert path.read_bytes() == b"existing evidence\n"


def test_summarize_medians_per_range(tmp_path: Path) -> None:
    results = [_fake_result(s, 2.0, e) for s, e in enumerate([0.1, 0.3, 0.5])]
    results += [_fake_result(s, 8.0, e) for s, e in enumerate([2.0, 4.0, 6.0])]
    path = tmp_path / "study.json"
    save_study(
        path,
        seed_block=0,
        seeds=range(3),
        control_cells=[(0.9, 1, 1.5)],
        ranges=[2.0, 8.0],
        results=results,
    )
    summary = summarize(load_study(path)["results"])
    assert [row["range_r"] for row in summary] == [2.0, 8.0]
    assert summary[0]["med_position_error"] == 0.3
    assert summary[0]["n_pass"] == 3
    assert summary[1]["med_position_error"] == 4.0
    assert summary[1]["n_pass"] == 0


def test_summarize_takes_true_medians_of_all_four_keys() -> None:
    results = [
        _run(2.0, 1.0, 3.0, 5.0, 7.0, True),
        _run(2.0, 2.0, 4.0, 6.0, 8.0, False),
        _run(2.0, 10.0, 20.0, 30.0, 40.0, False),
        _run(2.0, 100.0, 200.0, 300.0, 400.0, False),
    ]
    (row,) = summarize(results)
    assert row["med_position_error"] == 6.0
    assert row["med_mass_error"] == 12.0
    assert row["med_pos_std"] == 18.0
    assert row["med_mass_std"] == 24.0


def test_write_summary_figure_creates_png(tmp_path: Path) -> None:
    results = [_fake_result(s, r, 0.2 * r) for r in (2.0, 4.0) for s in range(3)]
    json_path = tmp_path / "study.json"
    save_study(
        json_path,
        seed_block=0,
        seeds=range(3),
        control_cells=[(0.9, 1, 1.5)],
        ranges=[2.0, 4.0],
        results=results,
    )
    png_path = tmp_path / "study.png"
    write_summary_figure(load_study(json_path), png_path)
    assert png_path.exists()
    assert png_path.stat().st_size > 0


ROOT = Path(__file__).resolve().parents[1]
BOTH = ["position-error", "mass-error"]
TOLERANCES = {
    "position_error_max": 1.0,
    "mass_error_max": 0.04,
    "far_std_factor_min": 20.0,
}


@pytest.fixture
def committed_study() -> dict[str, Any]:
    return load_study(ROOT / "assets/echolocation_range_study.json")


def test_range_mass_sentence_on_the_committed_study(
    committed_study: dict[str, Any],
) -> None:
    lower_mass, upper_mass = ECHO_MASS_RANGE
    guess = lower_mass + (upper_mass - lower_mass) / 2
    tolerance = committed_study["tolerances"]["mass_error_max"]

    sentence = clocks._echo_study.range_mass_sentence(committed_study)

    assert sentence == (
        "In the range study, a fixed guess halfway across the prior’s nominal "
        f"mass range, {guess:.4f}, would sit {abs(guess - ECHO_M_TRUE):.4f} from the "
        f"true mass of {ECHO_M_TRUE:.3f}, inside the mass tolerance of {tolerance:g}."
    )
    assert "0.0775" in sentence
    assert "0.0025" in sentence


@pytest.mark.parametrize("index", [0, 1, -1], ids=["first", "second", "last"])
def test_range_mass_sentence_checks_the_truth_against_every_run(
    committed_study: dict[str, Any], index: int
) -> None:
    """An early run is edited as well as the last: a check of the last run
    alone would pass an edit of the last run."""
    study = deepcopy(committed_study)
    study["results"][index]["mean"][3] += 0.01
    edited = index % len(study["results"])

    with pytest.raises(ValueError, match=rf"result {edited} mass_error.*ECHO_M_TRUE"):
        clocks._echo_study.range_mass_sentence(study)


def test_range_mass_sentence_rejects_a_guess_outside_the_tolerance(
    committed_study: dict[str, Any],
) -> None:
    study = deepcopy(committed_study)
    study["tolerances"]["mass_error_max"] = 0.001

    with pytest.raises(ValueError, match="midpoint.*tolerance"):
        clocks._echo_study.range_mass_sentence(study)


def test_committed_pos_std_is_the_quadrature_of_std(
    committed_study: dict[str, Any],
) -> None:
    results = committed_study["results"]
    assert len(results) == 72
    for run in results:
        assert math.isclose(
            run["pos_std"],
            math.hypot(*run["std"][:3]),
            rel_tol=1e-12,
            abs_tol=1e-15,
        )


def test_error_spread_correlations_on_the_committed_study(
    committed_study: dict[str, Any],
) -> None:
    overall = clocks._echo_study.error_spread_correlations(committed_study)
    at_6_1 = clocks._echo_study.error_spread_correlations(committed_study, 6.1)
    at_8_0 = clocks._echo_study.error_spread_correlations(committed_study, 8.0)
    assert tuple(round(value, 3) for value in overall) == (0.887, 0.664)
    assert tuple(round(value, 3) for value in at_6_1) == (-0.965, -0.986)
    assert tuple(round(value, 3) for value in at_8_0) == (-0.545, -0.965)


def test_range_spread_sentence_on_the_committed_study(
    committed_study: dict[str, Any],
) -> None:
    assert clocks._echo_study.range_spread_sentence(committed_study) == (
        "From the closest range to the farthest, the filter’s median claimed "
        "position spread grows about 67-fold alongside rising median position "
        "error."
    )


@pytest.mark.parametrize(
    ("ratio", "fold"),
    [
        pytest.param(0.5, None, id="a_fall"),
        pytest.param(1.0, None, id="no_growth"),
        pytest.param(1.4, None, id="growth_that_prints_as_one_fold"),
        pytest.param(1.6, "2", id="growth_that_prints_as_two_fold"),
    ],
)
def test_range_spread_sentence_folds(
    committed_study: dict[str, Any], ratio: float, fold: str | None
) -> None:
    study = deepcopy(committed_study)
    results = study["results"]
    ranges = sorted({run["range_r"] for run in results})
    closest = median(run["pos_std"] for run in results if run["range_r"] == ranges[0])
    targets = {
        range_r: closest * (1.0 + (ratio - 1.0) * i / (len(ranges) - 1))
        for i, range_r in enumerate(ranges)
    }
    for run in results:
        run["pos_std"] = targets[run["range_r"]]

    if fold is None:
        with pytest.raises(ValueError, match="2-fold"):
            clocks._echo_study.range_spread_sentence(study)
    else:
        sentence = clocks._echo_study.range_spread_sentence(study)
        assert f"grows about {fold}-fold alongside" in sentence


@pytest.mark.parametrize(
    "farthest_error",
    [
        pytest.param(1.0, id="equal_to_closest"),
        pytest.param(0.9, id="below_closest"),
    ],
)
def test_range_spread_sentence_needs_rising_error(
    committed_study: dict[str, Any], farthest_error: float
) -> None:
    study = deepcopy(committed_study)
    ranges = sorted({run["range_r"] for run in study["results"]})
    # Intermediate values stay below closest so the Spearman trend with range
    # stays positive while farthest <= closest fails the endpoint guard alone.
    targets = dict(zip(ranges, [1.0, 0.2, 0.3, 0.4, 0.5, farthest_error], strict=True))
    for run in study["results"]:
        run["position_error"] = targets[run["range_r"]]

    with pytest.raises(
        ValueError,
        match=(
            "median position error is not strictly higher at the farthest "
            "range than at the closest"
        ),
    ):
        clocks._echo_study.range_spread_sentence(study)


@pytest.mark.parametrize("key", ["pos_std", "position_error"])
def test_range_spread_sentence_needs_positive_trend(
    committed_study: dict[str, Any], key: str
) -> None:
    study = deepcopy(committed_study)
    ranges = sorted({run["range_r"] for run in study["results"]})
    # Farthest (2.0) is 2x closest (1.0), so the endpoint and fold guards pass
    # while the Spearman rank correlation with range is negative (-1/7).
    targets = dict(zip(ranges, [1.0, 10.0, 9.0, 8.0, 7.0, 2.0], strict=True))
    for run in study["results"]:
        run[key] = targets[run["range_r"]]

    with pytest.raises(ValueError, match="positively correlated with range"):
        clocks._echo_study.range_spread_sentence(study)


def test_paired_spread_sentence_on_the_committed_study(
    committed_study: dict[str, Any],
) -> None:
    assert clocks._echo_study.paired_spread_sentence(committed_study) == (
        "Pairing each run’s error with its own claimed spread reverses the "
        "story inside the two farthest ranges. Overall across all 72 runs, "
        "larger errors go with wider spreads, yet inside both far ranges "
        "larger errors tend to come with smaller spreads. At 6.1 circumradii, "
        "the run with the largest position error (2.66 model units) claimed "
        "the smallest spread (1.33), while the run with the smallest error "
        "(0.29) claimed the largest spread (2.41)."
    )


def test_paired_spread_sentence_refuses_the_408_409_swap(
    committed_study: dict[str, Any],
) -> None:
    study = deepcopy(committed_study)
    at_6_1 = [run for run in study["results"] if run["range_r"] == 6.1]
    run_408 = next(run for run in at_6_1 if run["seed"] == 408)
    run_409 = next(run for run in at_6_1 if run["seed"] == 409)
    run_408["pos_std"], run_409["pos_std"] = run_409["pos_std"], run_408["pos_std"]

    pos_corr, mass_corr = clocks._echo_study.error_spread_correlations(study, 6.1)
    assert round(pos_corr, 3) == -0.951
    assert mass_corr < 0

    with pytest.raises(ValueError, match="largest position error.*smallest spread"):
        clocks._echo_study.paired_spread_sentence(study)


def test_paired_spread_sentence_refuses_the_405_410_swap(
    committed_study: dict[str, Any],
) -> None:
    study = deepcopy(committed_study)
    at_6_1 = [run for run in study["results"] if run["range_r"] == 6.1]
    run_405 = next(run for run in at_6_1 if run["seed"] == 405)
    run_410 = next(run for run in at_6_1 if run["seed"] == 410)
    run_405["pos_std"], run_410["pos_std"] = run_410["pos_std"], run_405["pos_std"]

    pos_corr, mass_corr = clocks._echo_study.error_spread_correlations(study, 6.1)
    assert pos_corr < 0
    assert mass_corr < 0

    with pytest.raises(ValueError, match="smallest position error.*largest spread"):
        clocks._echo_study.paired_spread_sentence(study)


@pytest.mark.parametrize("range_r", [6.1, 8.0])
@pytest.mark.parametrize(
    ("error_key", "spread_key"),
    [
        pytest.param("position_error", "pos_std", id="position"),
        pytest.param("mass_error", "mass_std", id="mass"),
    ],
)
def test_paired_spread_sentence_needs_negative_far_correlations(
    committed_study: dict[str, Any],
    range_r: float,
    error_key: str,
    spread_key: str,
) -> None:
    study = deepcopy(committed_study)
    for run in study["results"]:
        if run["range_r"] == range_r:
            run[spread_key] = 2.0 * run[error_key]

    with pytest.raises(ValueError, match=rf"{range_r:g}.*negative"):
        clocks._echo_study.paired_spread_sentence(study)


@pytest.mark.parametrize(
    "spread_key",
    [
        pytest.param("pos_std", id="position"),
        pytest.param("mass_std", id="mass"),
    ],
)
def test_paired_spread_sentence_needs_positive_overall_correlations(
    committed_study: dict[str, Any], spread_key: str
) -> None:
    study = deepcopy(committed_study)
    for run in study["results"]:
        if run["range_r"] < 6.1:
            run[spread_key] = 100.0 / run["range_r"]

    with pytest.raises(ValueError, match="overall.*positive"):
        clocks._echo_study.paired_spread_sentence(study)


@pytest.mark.parametrize(
    ("key", "want_max"),
    [
        pytest.param("position_error", True, id="max_position_error"),
        pytest.param("position_error", False, id="min_position_error"),
        pytest.param("pos_std", False, id="min_pos_std"),
        pytest.param("pos_std", True, id="max_pos_std"),
    ],
)
def test_paired_spread_sentence_refuses_a_tied_extreme(
    committed_study: dict[str, Any], key: str, want_max: bool
) -> None:
    study = deepcopy(committed_study)
    at_6_1 = sorted(
        (run for run in study["results"] if run["range_r"] == 6.1),
        key=lambda run: run[key],
    )
    if want_max:
        at_6_1[-2][key] = at_6_1[-1][key]
    else:
        at_6_1[1][key] = at_6_1[0][key]

    with pytest.raises(ValueError, match=rf"tied.*{key}"):
        clocks._echo_study.paired_spread_sentence(study)


def _run(range_r, position_error, mass_error, pos_std, mass_std, passed):
    return {
        "range_r": range_r,
        "position_error": position_error,
        "mass_error": mass_error,
        "pos_std": pos_std,
        "mass_std": mass_std,
        "passed": passed,
    }


def literal_study(**tolerances: float) -> dict:
    return {
        "tolerances": {**TOLERANCES, **tolerances},
        "ranges": [2.0, 4.0],
        "results": [
            _run(2.0, 0.05, 0.002, 0.04, 0.002, True),
            _run(2.0, 0.10, 0.050, 0.06, 0.003, False),  # inside position, outside mass
            _run(2.0, 0.20, 0.004, 0.08, 0.004, False),  # inside both; flag disagrees
            _run(4.0, 1.50, 0.010, 1.20, 0.020, False),  # outside position
            _run(4.0, 1.00, 0.040, 0.90, 0.030, True),  # exactly on both limits
            _run(4.0, 2.50, 0.030, 1.60, 0.025, False),
        ],
    }


def _drawn(study: dict, theme: str):
    with style(theme) as colors:
        fig = range_study_figure(study, colors)
    return fig, colors


def _axes(fig):
    top, bottom = fig.axes
    return top, bottom


def _texts(ax, text: str) -> list:
    return [t for t in ax.texts if t.get_text() == text and t.get_visible()]


def _counts(fig) -> list[str]:
    top, _ = _axes(fig)
    texts = [t for t in top.texts if t.get_gid() == "pass-count"]
    assert all(t.get_visible() for t in texts)
    return [t.get_text() for t in sorted(texts, key=lambda t: t.get_position()[0])]


@pytest.fixture(autouse=True)
def _close_figures():
    yield
    plt.close("all")


@pytest.mark.parametrize("theme", THEMES)
def test_range_study_figure_size_and_axes(theme: str) -> None:
    fig, _ = _drawn(literal_study(), theme)
    top, bottom = _axes(fig)
    assert tuple(fig.get_size_inches()) == (7.5, 5.4)
    assert [ax.get_gid() for ax in fig.axes] == BOTH
    assert top.get_yscale() == "log"
    assert bottom.get_yscale() == "log"
    assert top.get_shared_x_axes().joined(top, bottom)
    assert top.get_title() == ""
    assert bottom.get_title() == ""
    assert fig.get_suptitle() == ""
    assert top.get_ylabel() == "position error (model units)"
    assert bottom.get_ylabel() == "mass error (model units)"
    assert bottom.get_xlabel() == "range (circumradii)"
    assert gid_census(fig) == {
        "runs": BOTH,
        "median-error": BOTH,
        "median-spread": BOTH,
        "median-error-line": BOTH,
        "median-spread-line": BOTH,
        "limit": BOTH,
        "pass-count": ["position-error", "position-error"],
        "pass-count-label": ["position-error"],
    }


@pytest.mark.parametrize("theme", THEMES)
def test_range_study_figure_axes(theme: str, committed_study: dict[str, Any]) -> None:
    fig, _ = _drawn(committed_study, theme)
    top, bottom = _axes(fig)
    expected_ranges = [2.0, 2.6, 3.5, 4.6, 6.1, 8.0]
    for ax in (top, bottom):
        assert ax.get_xscale() == "log"
        np.testing.assert_array_equal(ax.get_xticks(), expected_ranges)
        assert isinstance(ax.xaxis.get_minor_locator(), NullLocator)
        assert len(ax.get_xticks(minor=True)) == 0
    assert [t.get_text() for t in bottom.get_xticklabels()] == [
        f"{range_r:g}" for range_r in expected_ranges
    ]


@pytest.mark.parametrize("theme", THEMES)
def test_runs_are_faint_ink_dots(theme: str) -> None:
    fig, colors = _drawn(literal_study(), theme)
    results = literal_study()["results"]
    for ax, key in zip(_axes(fig), ("position_error", "mass_error")):
        runs = one(ax, "runs")
        assert list(runs.get_xdata()) == [2.0, 2.0, 2.0, 4.0, 4.0, 4.0]
        assert list(runs.get_ydata()) == [r[key] for r in results]
        assert runs.get_marker() == "o"
        assert runs.get_linestyle() == "None"
        assert to_hex(runs.get_color()) == colors.ink
        assert_marks_drawn(runs)


@pytest.mark.parametrize("theme", THEMES)
def test_medians_and_spreads_come_from_summarize(theme: str) -> None:
    fig, colors = _drawn(literal_study(), theme)
    summary = summarize(literal_study()["results"])
    expected = {
        "position-error": (
            [0.10, 1.50],
            [0.06, 1.20],
            "med_position_error",
            "med_pos_std",
        ),
        "mass-error": (
            [0.004, 0.030],
            [0.003, 0.025],
            "med_mass_error",
            "med_mass_std",
        ),
    }
    for ax in _axes(fig):
        errors, spreads, error_key, spread_key = expected[ax.get_gid()]
        for gid, values, key, colour, marker, ranges in (
            (
                "median-error",
                errors,
                error_key,
                colors.ink,
                "o",
                [2.0 * 1.04, 4.0 * 1.04],
            ),
            (
                "median-spread",
                spreads,
                spread_key,
                colors.belief,
                "s",
                [2.0 / 1.04, 4.0 / 1.04],
            ),
        ):
            markers, line = one(ax, gid), one(ax, f"{gid}-line")
            for artist in (markers, line):
                assert_drawn(artist)
                assert list(artist.get_xdata()) == pytest.approx(ranges)
                assert list(artist.get_ydata()) == pytest.approx(values)
                assert list(artist.get_ydata()) == [row[key] for row in summary]
                assert to_hex(artist.get_color()) == colour
            assert markers.get_marker() == marker
            assert markers.get_linestyle() == "None"
            assert line.get_marker() == "None"
            assert line.get_linestyle() == "-"


@pytest.mark.parametrize("theme", THEMES)
def test_range_study_medians_are_set_apart_by_series(
    theme: str, committed_study: dict[str, Any]
) -> None:
    """The square sits left of its range and the circle right, so neither hides
    the other; everything else stays at the range itself."""
    fig, _ = _drawn(committed_study, theme)
    top, bottom = _axes(fig)
    results = committed_study["results"]
    ranges = sorted({run["range_r"] for run in results})
    for ax in (top, bottom):
        spread, spread_line = one(ax, "median-spread"), one(ax, "median-spread-line")
        error, error_line = one(ax, "median-error"), one(ax, "median-error-line")
        for artist in (spread, spread_line):
            assert list(artist.get_xdata()) == pytest.approx([r / 1.04 for r in ranges])
        for artist in (error, error_line):
            assert list(artist.get_xdata()) == pytest.approx([r * 1.04 for r in ranges])
        assert list(spread_line.get_ydata()) == list(spread.get_ydata())
        assert list(error_line.get_ydata()) == list(error.get_ydata())

        # Both marker series sit above both lines, the circles drawn last.
        assert spread.get_zorder() == error.get_zorder()
        assert spread.get_zorder() > max(
            spread_line.get_zorder(), error_line.get_zorder()
        )
        children = ax.get_children()
        assert children.index(error) > children.index(spread)

        assert list(one(ax, "runs").get_xdata()) == [r["range_r"] for r in results]
        assert list(ax.get_xticks()) == ranges
    counts = [t for t in top.texts if t.get_gid() == "pass-count"]
    assert sorted(t.get_position()[0] for t in counts) == ranges
    for gid in ("median-error", "median-spread"):
        assert list(one(top, gid).get_xdata()) == list(one(bottom, gid).get_xdata())


@pytest.mark.parametrize("theme", THEMES)
def test_median_lines_take_no_marker_from_the_callers_rcparams(theme: str) -> None:
    with matplotlib.rc_context({"lines.marker": "D"}):
        fig, _ = _drawn(literal_study(), theme)
    for ax in _axes(fig):
        for gid in ("median-error-line", "median-spread-line"):
            assert one(ax, gid).get_marker() == "None"


@pytest.mark.parametrize("theme", THEMES)
def test_limits_are_the_studys_tolerances(theme: str) -> None:
    fig, colors = _drawn(literal_study(), theme)
    for ax, value in zip(_axes(fig), (1.0, 0.04)):
        limit = one(ax, "limit")
        assert_drawn(limit)
        assert list(limit.get_ydata()) == [value, value]
        assert limit.get_linestyle() == "--"
        assert to_hex(limit.get_color()) == colors.threshold


def test_limits_follow_the_study() -> None:
    fig, _ = _drawn(
        literal_study(position_error_max=2.0, mass_error_max=0.035), "light"
    )
    top, bottom = _axes(fig)
    assert list(one(top, "limit").get_ydata()) == [2.0, 2.0]
    assert list(one(bottom, "limit").get_ydata()) == [0.035, 0.035]
    assert len(_texts(top, "limit 2.0")) == 1
    assert len(_texts(bottom, "limit 0.035")) == 1
    assert _counts(fig) == ["2", "1"]


@pytest.mark.parametrize(
    ("tolerances", "counts"),
    [
        pytest.param({"position_error_max": 2.0}, ["2", "2"], id="position_changed"),
        pytest.param({"mass_error_max": 0.003}, ["1", "0"], id="mass_changed"),
    ],
)
def test_pass_counts_follow_each_tolerance(tolerances: dict, counts: list[str]) -> None:
    fig, _ = _drawn(literal_study(**tolerances), "light")
    assert _counts(fig) == counts


def test_the_pass_counts_and_their_label_sit_above_the_top_panel() -> None:
    fig, _ = _drawn(literal_study(), "light")
    top, _ = _axes(fig)
    fig.canvas.draw()
    counts = [t for t in top.texts if t.get_gid() == "pass-count"]
    (label,) = [t for t in top.texts if t.get_gid() == "pass-count-label"]
    assert len(counts) > 1
    top_edge = top.get_window_extent().y1
    for text in [*counts, label]:
        _, y = text.get_transform().transform(text.get_position())
        assert y > top_edge, f"{text.get_text()!r} sits at {y}, panel top {top_edge}"
    for text in counts:
        # x in data coordinates, y in axes coordinates (above the panel).
        x_range, y_axes = text.get_position()
        display_x, _ = text.get_transform().transform(text.get_position())
        data_x, _ = top.transData.transform((x_range, 1.0))
        assert display_x == pytest.approx(data_x)
        _, read_y = top.transAxes.inverted().transform(
            text.get_transform().transform(text.get_position())
        )
        assert read_y > 1.0
        assert read_y == pytest.approx(y_axes)
        assert y_axes > 1.0
    # The label is placed in axes coordinates throughout.
    assert label.get_transform().contains_branch_seperately(top.transAxes) == (
        True,
        True,
    )


def test_pass_counts_use_both_limits() -> None:
    fig, colors = _drawn(literal_study(), "light")
    top, _ = _axes(fig)
    texts = [t for t in top.texts if t.get_gid() == "pass-count"]
    pairs = sorted((t.get_position()[0], t.get_text()) for t in texts)
    assert pairs == [(2.0, "2"), (4.0, "1")]
    label = [
        t
        for ax in fig.axes
        for t in ax.texts
        if t.get_text() == "runs within both limits" and t.get_visible()
    ]
    assert len(label) == 1
    for text in [*texts, *label]:
        assert text.get_visible()
        assert to_hex(text.get_color()) == colors.muted


@pytest.mark.parametrize("theme", THEMES)
def test_labels_sit_on_their_axes(theme: str) -> None:
    fig, colors = _drawn(literal_study(), theme)
    top, bottom = _axes(fig)
    for text, colour in (
        ("median error", colors.ink),
        ("median posterior s.d.", colors.belief),
        ("limit 1.0", colors.threshold),
    ):
        (found,) = _texts(top, text)
        assert to_hex(found.get_color()) == colour
    assert len(_texts(top, "runs within both limits")) == 1
    (found,) = _texts(bottom, "limit 0.04")
    assert to_hex(found.get_color()) == colors.threshold
    assert _texts(bottom, "median error") == []
    assert _texts(bottom, "median posterior s.d.") == []
    # The labels are anchored at the middle range itself, not at the shifted
    # medians. With only two ranges, the middle one is the first.
    first = summarize(literal_study()["results"])[0]
    (error,) = _texts(top, "median error")
    (spread,) = _texts(top, "median posterior s.d.")
    assert error.xy == (2.0, first["med_position_error"])
    assert spread.xy == (2.0, first["med_pos_std"])


@pytest.mark.parametrize("theme", THEMES)
def test_labels_anchor_at_the_committed_studys_middle_range(
    theme: str, committed_study: dict[str, Any]
) -> None:
    fig, _ = _drawn(committed_study, theme)
    top, _ = _axes(fig)
    (error,) = _texts(top, "median error")
    (spread,) = _texts(top, "median posterior s.d.")
    assert error.xy == pytest.approx((3.5, 0.2645753779))
    assert spread.xy == pytest.approx((3.5, 0.3898641457))


def _study_at(*ranges: float) -> dict:
    """The literal study's near runs, repeated at each of ``ranges``."""
    study = literal_study()
    near = study["results"][:3]
    study["ranges"] = list(ranges)
    study["results"] = [{**run, "range_r": r} for r in ranges for run in near]
    return study


@pytest.mark.parametrize("theme", THEMES)
def test_range_study_medians_stay_by_their_own_range_when_ranges_are_close(
    theme: str,
) -> None:
    ranges = [2.0, 5.0, 5.2]
    fig, _ = _drawn(_study_at(5.2, 2.0, 5.0), theme)
    for ax in _axes(fig):
        for series, side in (("median-spread", -1), ("median-error", 1)):
            for gid in (series, f"{series}-line"):
                for x, own in zip(one(ax, gid).get_xdata(), ranges, strict=True):
                    distance = abs(math.log(x / own))
                    assert all(
                        distance < abs(math.log(x / other))
                        for other in ranges
                        if other != own
                    ), (gid, own, x)
                    assert side * (x - own) > 0, (gid, own, x)


@pytest.mark.parametrize("theme", THEMES)
def test_range_study_medians_on_a_single_range_take_the_full_offset(
    theme: str,
) -> None:
    fig, _ = _drawn(_study_at(5.0), theme)
    for ax in _axes(fig):
        assert list(one(ax, "median-spread").get_xdata()) == [5.0 / 1.04]
        assert list(one(ax, "median-error").get_xdata()) == [5.0 * 1.04]


def test_changing_one_run_moves_its_artists() -> None:
    original, _ = _drawn(literal_study(), "light")
    study = literal_study()
    study["results"][0]["position_error"] = 0.5
    changed, _ = _drawn(study, "light")
    top, bottom = _axes(changed)
    assert one(top, "runs").get_ydata()[0] == 0.5
    assert list(one(top, "median-error").get_ydata()) == pytest.approx([0.20, 1.50])
    old_bottom = _axes(original)[1]
    for gid in ("runs", "median-error", "median-spread"):
        assert np.array_equal(
            one(bottom, gid).get_ydata(), one(old_bottom, gid).get_ydata()
        )


@pytest.mark.parametrize("theme", THEMES)
def test_range_study_on_the_committed_study(
    theme: str, committed_study: dict[str, Any]
) -> None:
    fig, _ = _drawn(committed_study, theme)
    top, bottom = _axes(fig)
    counts = [t for t in top.texts if t.get_gid() == "pass-count"]
    counts.sort(key=lambda t: t.get_position()[0])
    assert [t.get_text() for t in counts] == ["12", "12", "11", "8", "3", "0"]
    assert [t.get_position()[0] for t in counts] == [2.0, 2.6, 3.5, 4.6, 6.1, 8.0]
    assert list(one(top, "limit").get_ydata()) == [1.0, 1.0]
    assert list(one(bottom, "limit").get_ydata()) == [0.04, 0.04]
    summary = summarize(committed_study["results"])
    assert list(one(top, "median-error").get_ydata()) == [
        r["med_position_error"] for r in summary
    ]
    assert list(one(bottom, "median-error").get_ydata()) == [
        r["med_mass_error"] for r in summary
    ]


@pytest.mark.parametrize("theme", THEMES)
def test_plotted_median_spread_is_statistics_median(
    theme: str, committed_study: dict[str, Any]
) -> None:
    fig, _ = _drawn(committed_study, theme)
    top, bottom = _axes(fig)
    results = committed_study["results"]
    ranges = sorted({run["range_r"] for run in results})
    expected_pos = [
        median(run["pos_std"] for run in results if run["range_r"] == range_r)
        for range_r in ranges
    ]
    expected_mass = [
        median(run["mass_std"] for run in results if run["range_r"] == range_r)
        for range_r in ranges
    ]
    shifted = pytest.approx([range_r / 1.04 for range_r in ranges])
    assert list(one(top, "median-spread").get_xdata()) == shifted
    assert list(one(top, "median-spread").get_ydata()) == expected_pos
    assert list(one(bottom, "median-spread").get_xdata()) == shifted
    assert list(one(bottom, "median-spread").get_ydata()) == expected_mass


@pytest.mark.parametrize("theme", THEMES)
def test_every_visible_colour_is_in_the_palette(
    theme: str, committed_study: dict[str, Any]
) -> None:
    fig, colors = _drawn(committed_study, theme)
    assert visible_colours(fig) <= palette_hexes(colors)


_MAGENTA = {"figure.facecolor": "magenta", "savefig.facecolor": "magenta"}


def test_write_summary_figure_saves_the_light_range_study(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    study = literal_study()
    path = tmp_path / "study.png"
    built: list[tuple] = []
    saved: list[tuple] = []
    save_faces: list[str] = []
    real_build = clocks._echo_study.range_study_figure
    real_save = clocks._echo_study.save_png

    def build_spy(passed_study, colors):
        face = to_hex(matplotlib.rcParams["figure.facecolor"])
        fig = real_build(passed_study, colors)
        built.append((passed_study, colors, fig, face))
        return fig

    def save_spy(fig, target):
        saved.append((fig, target))
        save_faces.append(to_hex(matplotlib.rcParams["figure.facecolor"]))
        real_save(fig, target)

    monkeypatch.setattr(clocks._echo_study, "range_study_figure", build_spy)
    monkeypatch.setattr(clocks._echo_study, "save_png", save_spy)
    with matplotlib.rc_context(_MAGENTA):
        clocks._echo_study.write_summary_figure(study, path)
    assert len(built) == 1
    passed_study, colors, fig, face = built[0]
    assert passed_study is study
    assert colors == palette("light")
    assert face == palette("light").background
    assert len(saved) == 1
    assert saved[0][0] is fig
    assert saved[0][1] == path
    assert save_faces == [palette("light").background]


def test_write_summary_figure_output(tmp_path: Path) -> None:
    path = tmp_path / "study.png"
    with matplotlib.rc_context(_MAGENTA):
        clocks._echo_study.write_summary_figure(literal_study(), path)
    assert png_size(path) == (1500, 1080)
    pixel = matplotlib.image.imread(path)[0, 0]
    np.testing.assert_allclose(
        pixel[:3], to_rgb(palette("light").background), rtol=0, atol=1 / 255
    )
    assert pixel[3] == 1.0


def test_viz_exports_the_range_study_figure() -> None:
    assert clocks.viz.range_study_figure is clocks._echo_study.range_study_figure
    assert "range_study_figure" in clocks.viz.__all__


def _paired_axes(fig: plt.Figure) -> tuple[plt.Axes, plt.Axes, plt.Axes, plt.Axes]:
    by_gid = {ax.get_gid(): ax for ax in fig.axes}
    return (
        by_gid["paired-position-all"],
        by_gid["paired-mass-all"],
        by_gid["paired-position-far"],
        by_gid["paired-mass-far"],
    )


def _assert_paired_offsets(fig: plt.Figure, study: dict[str, Any]) -> None:
    results = study["results"]
    ranges = sorted({run["range_r"] for run in results})
    far_near, farthest = ranges[-2], ranges[-1]
    groups = {
        "near-runs": [run for run in results if run["range_r"] < far_near],
        "far-near-runs": [run for run in results if run["range_r"] == far_near],
        "farthest-runs": [run for run in results if run["range_r"] == farthest],
    }
    ax_pos_all, ax_mass_all, ax_pos_far, ax_mass_far = _paired_axes(fig)
    panel_specs = (
        (
            ax_pos_all,
            "pos_std",
            "position_error",
            ("near-runs", "far-near-runs", "farthest-runs"),
        ),
        (
            ax_mass_all,
            "mass_std",
            "mass_error",
            ("near-runs", "far-near-runs", "farthest-runs"),
        ),
        (
            ax_pos_far,
            "pos_std",
            "position_error",
            ("far-near-runs", "farthest-runs"),
        ),
        (
            ax_mass_far,
            "mass_std",
            "mass_error",
            ("far-near-runs", "farthest-runs"),
        ),
    )
    for ax, spread_key, error_key, expected_gids in panel_specs:
        scatters = [c for c in ax.collections if isinstance(c, PathCollection)]
        assert {c.get_gid() for c in scatters} == set(expected_gids)
        for gid in expected_gids:
            scatter = one(ax, gid)
            assert isinstance(scatter, PathCollection)
            actual = np.asarray(scatter.get_offsets(), dtype=float)
            expected = np.array(
                [[run[spread_key], run[error_key]] for run in groups[gid]],
                dtype=float,
            )
            assert actual.shape == expected.shape
            actual_sorted = np.array(
                sorted((float(x), float(y)) for x, y in actual), dtype=float
            )
            expected_sorted = np.array(
                sorted((float(x), float(y)) for x, y in expected), dtype=float
            )
            np.testing.assert_allclose(
                actual_sorted, expected_sorted, rtol=1e-12, atol=0
            )


def test_paired_spread_figure_pairs_each_run(committed_study: dict[str, Any]) -> None:
    results = committed_study["results"]
    assert {run["range_r"] for run in results if run["range_r"] < 6.1} == {
        2.0,
        2.6,
        3.5,
        4.6,
    }
    assert sum(run["range_r"] == 6.1 for run in results) == 12
    assert sum(run["range_r"] == 8.0 for run in results) == 12
    with style("light") as colors:
        fig = clocks._echo_study.paired_spread_figure(committed_study, colors)
    _assert_paired_offsets(fig, committed_study)


def test_independently_sorted_pairs_fail_the_pairing_check(
    committed_study: dict[str, Any],
) -> None:
    decoupled = deepcopy(committed_study)
    at_6_1 = [run for run in decoupled["results"] if run["range_r"] == 6.1]
    sorted_stds = sorted(run["pos_std"] for run in at_6_1)
    sorted_errs = sorted(run["position_error"] for run in at_6_1)
    for run, std_val, err_val in zip(at_6_1, sorted_stds, sorted_errs, strict=True):
        run["pos_std"] = std_val
        run["position_error"] = err_val

    with style("light") as colors:
        fig = clocks._echo_study.paired_spread_figure(decoupled, colors)
    with pytest.raises(AssertionError):
        _assert_paired_offsets(fig, committed_study)


@pytest.mark.parametrize("theme", THEMES)
def test_paired_spread_figure_axes(theme: str, committed_study: dict[str, Any]) -> None:
    results = committed_study["results"]
    far_runs = [run for run in results if run["range_r"] in (6.1, 8.0)]
    assert len(far_runs) == 24
    expected_pos_x = clocks._echo_study._zoom_bounds(
        [run["pos_std"] for run in far_runs]
    )
    expected_pos_y = clocks._echo_study._zoom_bounds(
        [run["position_error"] for run in far_runs]
    )
    expected_mass_x = clocks._echo_study._zoom_bounds(
        [run["mass_std"] for run in far_runs]
    )
    expected_mass_y = clocks._echo_study._zoom_bounds(
        [run["mass_error"] for run in far_runs]
    )
    for key, bounds in (
        ("pos_std", expected_pos_x),
        ("position_error", expected_pos_y),
        ("mass_std", expected_mass_x),
        ("mass_error", expected_mass_y),
    ):
        vals = [run[key] for run in far_runs]
        lo, hi = min(vals), max(vals)
        span = hi - lo
        assert bounds == pytest.approx(
            (max(0.5 * lo, lo - 0.05 * span), hi + 0.05 * span), rel=1e-12, abs=0
        )
    assert expected_mass_y[0] > 0
    assert expected_mass_y[0] == pytest.approx(0.000581, abs=1e-6)

    with style(theme) as colors:
        fig = clocks._echo_study.paired_spread_figure(committed_study, colors)
    assert tuple(fig.get_size_inches()) == (7.5, 5.4)
    assert [ax.get_gid() for ax in fig.axes] == [
        "paired-position-all",
        "paired-mass-all",
        "paired-position-far",
        "paired-mass-far",
    ]
    ax_pos_all, ax_mass_all, ax_pos_far, ax_mass_far = _paired_axes(fig)

    for ax in (ax_pos_all, ax_mass_all):
        assert ax.get_xscale() == "log"
        assert ax.get_yscale() == "log"
    for ax in (ax_pos_far, ax_mass_far):
        assert ax.get_xscale() == "linear"
        assert ax.get_yscale() == "linear"

    for ax in (ax_pos_all, ax_pos_far):
        assert ax.get_xlabel() == "claimed position s.d. (model units)"
    for ax in (ax_mass_all, ax_mass_far):
        assert ax.get_xlabel() == "claimed mass s.d. (model units)"

    assert ax_pos_far.get_xlim() == pytest.approx(expected_pos_x, rel=1e-12, abs=0)
    assert ax_pos_far.get_ylim() == pytest.approx(expected_pos_y, rel=1e-12, abs=0)
    assert ax_mass_far.get_xlim() == pytest.approx(expected_mass_x, rel=1e-12, abs=0)
    assert ax_mass_far.get_ylim() == pytest.approx(expected_mass_y, rel=1e-12, abs=0)
    assert ax_mass_far.get_ylim()[0] > 0

    for ax_top, ax_bot in ((ax_pos_all, ax_pos_far), (ax_mass_all, ax_mass_far)):
        box = one(ax_top, "far-zoom-box")
        assert isinstance(box, Line2D)
        x_lo, x_hi = ax_bot.get_xlim()
        y_lo, y_hi = ax_bot.get_ylim()
        np.testing.assert_allclose(
            box.get_xdata(), [x_lo, x_hi, x_hi, x_lo, x_lo], rtol=1e-12, atol=0
        )
        np.testing.assert_allclose(
            box.get_ydata(), [y_lo, y_lo, y_hi, y_hi, y_lo], rtol=1e-12, atol=0
        )
        assert [a for a in ax_bot.findobj() if a.get_gid() == "far-zoom-box"] == []

    for ax in (ax_pos_all, ax_mass_all, ax_pos_far, ax_mass_far):
        eq = one(ax, "equality")
        assert isinstance(eq, Line2D)
        x_lo, x_hi = ax.get_xlim()
        y_lo, y_hi = ax.get_ylim()
        expected_eq = [max(x_lo, y_lo), min(x_hi, y_hi)]
        assert expected_eq[0] < expected_eq[1]
        np.testing.assert_allclose(eq.get_xdata(), expected_eq, rtol=1e-12, atol=0)
        np.testing.assert_allclose(eq.get_ydata(), expected_eq, rtol=1e-12, atol=0)

    fig.canvas.draw()
    legend = ax_pos_all.get_legend()
    assert legend is not None
    assert [t.get_text() for t in legend.get_texts()] == [
        "2–4.6 circumradii",
        "6.1 circumradii",
        "8 circumradii",
        "error = spread",
    ]
    for other in (ax_mass_all, ax_pos_far, ax_mass_far):
        assert other.get_legend() is None
    leg_box = legend.get_window_extent()
    ax_box = ax_pos_all.get_window_extent()
    assert (leg_box.x0 + leg_box.x1) / 2 < (ax_box.x0 + ax_box.x1) / 2
    assert (leg_box.y0 + leg_box.y1) / 2 > (ax_box.y0 + ax_box.y1) / 2


def test_paired_spread_figure_omits_equality_when_disjoint_from_zoom(
    committed_study: dict[str, Any],
) -> None:
    study = deepcopy(committed_study)
    for run in study["results"]:
        if run["range_r"] in (6.1, 8.0):
            run["mass_std"] = 0.2 + 0.01 * (run["seed"] % 5)
            run["mass_error"] = 0.001 + 0.0001 * (run["seed"] % 5)
    with style("light") as colors:
        fig = clocks._echo_study.paired_spread_figure(study, colors)
    _, _, _, ax_mass_far = _paired_axes(fig)
    assert [a for a in ax_mass_far.findobj() if a.get_gid() == "equality"] == []


@pytest.mark.parametrize(
    "values",
    [
        pytest.param([], id="empty"),
        pytest.param([0.0, 1.0], id="zero_min"),
        pytest.param([1.0, 0.0], id="zero_later"),
        pytest.param([-0.1, 1.0], id="negative"),
        pytest.param([-3.0, -1.0], id="all_negative"),
        pytest.param([math.nan, 1.0], id="nan"),
        pytest.param([1.0, math.inf], id="inf"),
    ],
)
def test_zoom_bounds_refuses_non_positive(values: list[float]) -> None:
    with pytest.raises(ValueError, match="zoom bounds require"):
        clocks._echo_study._zoom_bounds(values)


@pytest.mark.parametrize(
    ("range_r", "key", "bad_value"),
    [
        pytest.param(2.0, "pos_std", 0.0, id="near_zero_pos_std"),
        pytest.param(2.0, "position_error", -0.1, id="near_neg_pos_error"),
        pytest.param(6.1, "mass_std", 0.0, id="far_zero_mass_std"),
        pytest.param(8.0, "mass_error", -0.01, id="farthest_neg_mass_error"),
    ],
)
def test_paired_spread_figure_refuses_non_positive_values(
    committed_study: dict[str, Any], range_r: float, key: str, bad_value: float
) -> None:
    study = deepcopy(committed_study)
    target = next(run for run in study["results"] if run["range_r"] == range_r)
    target[key] = bad_value
    before = set(plt.get_fignums())
    with style("light") as colors:
        with pytest.raises(
            ValueError, match=rf"paired_spread_figure requires finite positive {key}"
        ):
            clocks._echo_study.paired_spread_figure(study, colors)
    assert set(plt.get_fignums()) == before


def _assert_marker_shape(scatter: PathCollection, symbol: str) -> None:
    style_marker = MarkerStyle(symbol)
    expected = style_marker.get_path().transformed(style_marker.get_transform())
    (drawn,) = scatter.get_paths()
    np.testing.assert_array_equal(drawn.vertices, expected.vertices)
    np.testing.assert_array_equal(drawn.codes, expected.codes)


@pytest.mark.parametrize("theme", THEMES)
def test_paired_spread_figure_style(
    theme: str, committed_study: dict[str, Any]
) -> None:
    with style(theme) as colors:
        fig = clocks._echo_study.paired_spread_figure(committed_study, colors)
        fig.canvas.draw()
        assert off_palette(fig, colors) == set()

        ax_pos_all, ax_mass_all, ax_pos_far, ax_mass_far = _paired_axes(fig)
        assert gid_census(fig) == {
            "near-runs": ["paired-position-all", "paired-mass-all"],
            "far-near-runs": [
                "paired-position-all",
                "paired-mass-all",
                "paired-position-far",
                "paired-mass-far",
            ],
            "farthest-runs": [
                "paired-position-all",
                "paired-mass-all",
                "paired-position-far",
                "paired-mass-far",
            ],
            "far-zoom-box": ["paired-position-all", "paired-mass-all"],
            "equality": [
                "paired-position-all",
                "paired-mass-all",
                "paired-position-far",
                "paired-mass-far",
            ],
        }

        for ax in (ax_pos_all, ax_mass_all):
            near = one(ax, "near-runs")
            assert isinstance(near, PathCollection)
            assert_shown(near, "scatter")
            _assert_marker_shape(near, "o")
            np.testing.assert_array_equal(
                near.get_facecolors()[0, :3], to_rgba(colors.belief)[:3]
            )
            assert near.get_alpha() == pytest.approx(0.45)

            box = one(ax, "far-zoom-box")
            assert isinstance(box, Line2D)
            assert_shown(box, "line")
            assert to_hex(box.get_color()) == colors.grid
            assert box.get_linestyle() == ":"

        for ax in (ax_pos_all, ax_mass_all, ax_pos_far, ax_mass_far):
            far_near = one(ax, "far-near-runs")
            assert isinstance(far_near, PathCollection)
            assert_shown(far_near, "scatter")
            _assert_marker_shape(far_near, "s")
            np.testing.assert_array_equal(
                far_near.get_facecolors()[0, :3], to_rgba(colors.belief_alt)[:3]
            )
            assert far_near.get_alpha() == pytest.approx(0.9)
            assert far_near.get_zorder() == 3

            farthest = one(ax, "farthest-runs")
            assert isinstance(farthest, PathCollection)
            assert_shown(farthest, "scatter")
            _assert_marker_shape(farthest, "D")
            np.testing.assert_array_equal(
                farthest.get_facecolors()[0, :3], to_rgba(colors.truth)[:3]
            )
            assert farthest.get_alpha() == pytest.approx(0.9)
            assert farthest.get_zorder() == 4

            eq = one(ax, "equality")
            assert isinstance(eq, Line2D)
            assert_shown(eq, "line")
            assert to_hex(eq.get_color()) == colors.threshold
            assert eq.get_linestyle() == "--"
